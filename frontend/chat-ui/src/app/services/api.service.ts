import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable, Subject } from 'rxjs';

export interface ChatMessage {
  id?: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model_used?: string;
  latency_ms?: number;
  rag_context?: RetrievedChunk[];
  guardrails_applied?: boolean;
  created_at?: string;
  isStreaming?: boolean;
}

export interface RetrievedChunk {
  content: string;
  score: number;
  document_id: string;
  chunk_index: number;
  metadata: Record<string, any>;
}

export interface ChatSession {
  id: string;
  title: string;
  last_message?: string;
  created_at: string;
  updated_at: string;
}

export interface ChatRequest {
  message: string;
  session_id?: string | null;
  model?: string;
  enable_rag?: boolean;
  enable_guardrails?: boolean;
  stream?: boolean;
}

export interface IngestResponse {
  document_id: string;
  filename: string;
  chunk_count: number;
  status: string;
  message: string;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private baseUrl = '';  // Will be proxied in dev, or set to gateway URL

  constructor(private http: HttpClient) {
    // In production (Docker), use relative URLs; in dev, proxy handles it
    if (typeof window !== 'undefined' && window.location.hostname !== 'localhost') {
      this.baseUrl = '';
    }
  }

  private getGatewayUrl(): string {
    return this.baseUrl || 'http://localhost:8000';
  }

  private getRagUrl(): string {
    return 'http://localhost:8002';
  }

  // --- Health ---
  checkHealth(): Observable<any> {
    return this.http.get(`${this.getGatewayUrl()}/health`);
  }

  // --- Auth ---
  login(username: string, password: string): Observable<any> {
    return this.http.post(`${this.getGatewayUrl()}/auth/token`, { username, password });
  }

  // --- Sessions ---
  getSessions(): Observable<{ sessions: ChatSession[] }> {
    return this.http.get<{ sessions: ChatSession[] }>(`${this.getGatewayUrl()}/chat/sessions`);
  }

  getSessionMessages(sessionId: string): Observable<{ messages: ChatMessage[] }> {
    return this.http.get<{ messages: ChatMessage[] }>(
      `${this.getGatewayUrl()}/chat/sessions/${sessionId}/messages`
    );
  }

  // --- Chat (Non-Streaming) ---
  sendMessage(request: ChatRequest): Observable<any> {
    return this.http.post(`${this.getGatewayUrl()}/chat`, { ...request, stream: false });
  }

  // --- Chat (Streaming via SSE) ---
  sendMessageStream(request: ChatRequest): {
    messages$: Subject<{ delta: string; done: boolean; rag_context?: RetrievedChunk[]; guardrails_applied?: boolean; latency_ms?: number; model_used?: string; session_id?: string }>;
    abort: () => void;
  } {
    const subject = new Subject<any>();
    let abortController: AbortController | null = new AbortController();

    const url = `${this.getGatewayUrl()}/chat`;
    const body = JSON.stringify({ ...request, stream: true });

    fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      signal: abortController.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          subject.error(new Error(`HTTP ${response.status}: ${response.statusText}`));
          return;
        }

        const reader = response.body?.getReader();
        if (!reader) {
          subject.error(new Error('No response body'));
          return;
        }

        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed || !trimmed.startsWith('data: ')) continue;

            const dataStr = trimmed.slice(6);
            if (dataStr === '[DONE]') {
              subject.complete();
              return;
            }

            try {
              const data = JSON.parse(dataStr);
              subject.next(data);
              if (data.done) {
                subject.complete();
                return;
              }
            } catch {
              // Skip malformed JSON
            }
          }
        }

        subject.complete();
      })
      .catch((err) => {
        if (err.name !== 'AbortError') {
          subject.error(err);
        }
      });

    return {
      messages$: subject,
      abort: () => {
        abortController?.abort();
        abortController = null;
      },
    };
  }

  // --- Document Upload ---
  uploadDocument(file: File): Observable<IngestResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<IngestResponse>(`${this.getRagUrl()}/ingest-documents`, formData);
  }

  // --- Documents List ---
  getDocuments(): Observable<any> {
    return this.http.get(`${this.getRagUrl()}/documents`);
  }
}
