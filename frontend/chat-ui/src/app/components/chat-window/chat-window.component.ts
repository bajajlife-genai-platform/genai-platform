import {
  Component,
  Input,
  Output,
  EventEmitter,
  ViewChild,
  ElementRef,
  AfterViewChecked,
  OnChanges,
  SimpleChanges,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService, ChatMessage, RetrievedChunk } from '../../services/api.service';

@Component({
  selector: 'app-chat-window',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="chat-container">
      <!-- Header Bar -->
      <header class="chat-header">
        <div class="header-left">
          <button class="icon-btn mobile-menu" (click)="toggleSettings.emit()">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="3"/>
              <path d="M12 1v4M12 19v4M4.22 4.22l2.83 2.83M16.95 16.95l2.83 2.83M1 12h4M19 12h4M4.22 19.78l2.83-2.83M16.95 7.05l2.83-2.83"/>
            </svg>
          </button>
          <div class="header-info">
            <h1 class="header-title">Chat</h1>
            <div class="header-badges">
              <span class="badge badge-model">{{ selectedModel }}</span>
              <span class="badge badge-rag" *ngIf="enableRag">RAG</span>
              <span class="badge badge-guard" *ngIf="enableGuardrails">Guarded</span>
            </div>
          </div>
        </div>
        <div class="header-right">
          <button class="icon-btn" (click)="showUpload = !showUpload" title="Upload documents" id="upload-btn">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
              <polyline points="17 8 12 3 7 8"/>
              <line x1="12" y1="3" x2="12" y2="15"/>
            </svg>
          </button>
          <button class="icon-btn" (click)="toggleSettings.emit()" title="Settings" id="settings-btn">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="4" y1="21" x2="4" y2="14"/>
              <line x1="4" y1="10" x2="4" y2="3"/>
              <line x1="12" y1="21" x2="12" y2="12"/>
              <line x1="12" y1="8" x2="12" y2="3"/>
              <line x1="20" y1="21" x2="20" y2="16"/>
              <line x1="20" y1="12" x2="20" y2="3"/>
              <line x1="1" y1="14" x2="7" y2="14"/>
              <line x1="9" y1="8" x2="15" y2="8"/>
              <line x1="17" y1="16" x2="23" y2="16"/>
            </svg>
          </button>
        </div>
      </header>

      <!-- Upload Panel -->
      <div class="upload-panel" *ngIf="showUpload">
        <div class="upload-area"
          (dragover)="onDragOver($event)"
          (dragleave)="dragActive = false"
          (drop)="onDrop($event)"
          [class.drag-active]="dragActive"
        >
          <input type="file" #fileInput (change)="onFileSelected($event)" accept=".txt,.md,.pdf,.json" style="display:none">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" class="upload-icon">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="17 8 12 3 7 8"/>
            <line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          <p>Drag & drop a document or <button class="link-btn" (click)="fileInput.click()">browse</button></p>
          <span class="upload-hint">Supports .txt, .md, .pdf, .json</span>
        </div>
        <div *ngIf="uploadStatus" class="upload-status" [class.success]="uploadSuccess" [class.error]="!uploadSuccess">
          {{ uploadStatus }}
        </div>
      </div>

      <!-- Messages Area -->
      <div class="messages-area" #messagesContainer>
        <!-- Empty State -->
        <div *ngIf="messages.length === 0" class="empty-state">
          <div class="empty-icon">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>
          <h2>Enterprise GenAI Platform</h2>
          <p>Ask questions, upload documents for RAG-based retrieval, and explore AI capabilities with built-in safety guardrails.</p>
          <div class="suggestion-chips">
            <button class="chip" (click)="sendSuggestion('How does AI improve insurance claims processing?')">
              <span>🏥</span> AI in Claims Processing
            </button>
            <button class="chip" (click)="sendSuggestion('What are the model governance requirements?')">
              <span>📋</span> Model Governance
            </button>
            <button class="chip" (click)="sendSuggestion('Explain the information security policy')">
              <span>🔒</span> Security Policy
            </button>
          </div>
        </div>

        <!-- Chat Messages -->
        <div
          *ngFor="let msg of messages; let i = index; trackBy: trackMessage"
          class="message-row"
          [class.user]="msg.role === 'user'"
          [class.assistant]="msg.role === 'assistant'"
        >
          <!-- Avatar -->
          <div class="avatar" [class.user-avatar]="msg.role === 'user'" [class.ai-avatar]="msg.role === 'assistant'">
            <svg *ngIf="msg.role === 'user'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
            <svg *ngIf="msg.role === 'assistant'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>

          <!-- Message Content -->
          <div class="message-content">
            <div class="message-header">
              <span class="message-role">{{ msg.role === 'user' ? 'You' : 'AI Assistant' }}</span>
              <span class="message-meta" *ngIf="msg.latency_ms">{{ msg.latency_ms | number:'1.0-0' }}ms</span>
              <span class="message-meta model-tag" *ngIf="msg.model_used">{{ msg.model_used }}</span>
            </div>
            <div class="message-body" [innerHTML]="formatContent(msg.content)"></div>

            <!-- Typing Indicator -->
            <div *ngIf="msg.isStreaming && !msg.content" class="typing-indicator">
              <span></span><span></span><span></span>
            </div>

            <!-- RAG Context Drawer -->
            <div *ngIf="msg.rag_context && msg.rag_context.length > 0" class="rag-drawer">
              <button class="rag-toggle" (click)="toggleRagContext(i)">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                  <polyline points="14 2 14 8 20 8"/>
                </svg>
                {{ msg.rag_context.length }} sources retrieved
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
                  [style.transform]="expandedRag[i] ? 'rotate(180deg)' : 'rotate(0)'">
                  <path d="M6 9l6 6 6-6"/>
                </svg>
              </button>
              <div *ngIf="expandedRag[i]" class="rag-context-list">
                <div *ngFor="let chunk of msg.rag_context" class="rag-chunk">
                  <div class="rag-chunk-header">
                    <span class="rag-score">Score: {{ (chunk.score * 100) | number:'1.1-1' }}%</span>
                    <span class="rag-doc">Chunk #{{ chunk.chunk_index }}</span>
                  </div>
                  <p class="rag-chunk-text">{{ chunk.content }}</p>
                </div>
              </div>
            </div>

            <!-- Guardrails Badge -->
            <div *ngIf="msg.guardrails_applied" class="guardrail-badge">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
              </svg>
              Guardrails applied
            </div>
          </div>
        </div>
      </div>

      <!-- Input Area -->
      <div class="input-area">
        <div class="input-wrapper">
          <textarea
            #messageInput
            class="message-input"
            [(ngModel)]="inputText"
            (keydown)="onKeyDown($event)"
            placeholder="Type your message..."
            rows="1"
            id="message-input"
            [disabled]="isLoading"
          ></textarea>
          <button
            class="send-btn"
            [class.active]="inputText.trim().length > 0"
            [disabled]="!inputText.trim() || isLoading"
            (click)="sendMessage()"
            id="send-btn"
          >
            <svg *ngIf="!isLoading" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="22" y1="2" x2="11" y2="13"/>
              <polygon points="22 2 15 22 11 13 2 9 22 2"/>
            </svg>
            <div *ngIf="isLoading" class="spinner"></div>
          </button>
        </div>
        <p class="input-hint">Press Enter to send, Shift+Enter for new line</p>
      </div>
    </div>
  `,
  styles: [`
    .chat-container {
      display: flex;
      flex-direction: column;
      height: 100vh;
      position: relative;
    }

    /* --- Header --- */
    .chat-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: var(--space-sm) var(--space-lg);
      height: var(--header-height);
      background: var(--color-bg-glass);
      backdrop-filter: blur(20px);
      border-bottom: 1px solid var(--color-border);
      z-index: 10;
    }

    .header-left {
      display: flex;
      align-items: center;
      gap: var(--space-md);
    }

    .header-info {
      display: flex;
      align-items: center;
      gap: var(--space-md);
    }

    .header-title {
      font-size: var(--font-size-md);
      font-weight: 600;
    }

    .header-badges {
      display: flex;
      gap: var(--space-xs);
    }

    .badge {
      font-size: var(--font-size-xs);
      padding: 2px 8px;
      border-radius: var(--radius-full);
      font-weight: 500;
      letter-spacing: 0.02em;
    }

    .badge-model {
      background: var(--color-surface);
      color: var(--color-text-secondary);
      border: 1px solid var(--color-border);
    }

    .badge-rag {
      background: rgba(0, 230, 118, 0.1);
      color: var(--color-success);
      border: 1px solid rgba(0, 230, 118, 0.2);
    }

    .badge-guard {
      background: rgba(64, 196, 255, 0.1);
      color: var(--color-info);
      border: 1px solid rgba(64, 196, 255, 0.2);
    }

    .header-right {
      display: flex;
      gap: var(--space-xs);
    }

    .icon-btn {
      width: 36px;
      height: 36px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: transparent;
      color: var(--color-text-secondary);
      border-radius: var(--radius-md);
    }

    .icon-btn:hover {
      background: var(--color-surface-hover);
      color: var(--color-text-primary);
    }

    /* --- Upload Panel --- */
    .upload-panel {
      padding: var(--space-md) var(--space-lg);
      border-bottom: 1px solid var(--color-border);
      background: var(--color-bg-glass);
      backdrop-filter: blur(10px);
      animation: slideInUp 200ms;
    }

    .upload-area {
      border: 2px dashed var(--color-border);
      border-radius: var(--radius-lg);
      padding: var(--space-lg);
      text-align: center;
      cursor: pointer;
      transition: all var(--transition-base);
      color: var(--color-text-secondary);
    }

    .upload-area:hover,
    .upload-area.drag-active {
      border-color: var(--color-accent-primary);
      background: var(--color-accent-glow);
    }

    .upload-icon {
      color: var(--color-text-muted);
      margin-bottom: var(--space-sm);
    }

    .upload-area p {
      font-size: var(--font-size-sm);
      margin-bottom: var(--space-xs);
    }

    .upload-hint {
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
    }

    .link-btn {
      background: none;
      color: var(--color-accent-primary);
      font-size: var(--font-size-sm);
      text-decoration: underline;
      padding: 0;
    }

    .upload-status {
      margin-top: var(--space-sm);
      padding: var(--space-sm) var(--space-md);
      border-radius: var(--radius-md);
      font-size: var(--font-size-xs);
    }

    .upload-status.success {
      background: rgba(0, 230, 118, 0.1);
      color: var(--color-success);
      border: 1px solid rgba(0, 230, 118, 0.2);
    }

    .upload-status.error {
      background: rgba(255, 82, 82, 0.1);
      color: var(--color-error);
      border: 1px solid rgba(255, 82, 82, 0.2);
    }

    /* --- Messages Area --- */
    .messages-area {
      flex: 1;
      overflow-y: auto;
      padding: var(--space-lg) 0;
    }

    /* --- Empty State --- */
    .empty-state {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 100%;
      text-align: center;
      padding: var(--space-2xl);
      animation: fadeIn 500ms;
    }

    .empty-icon {
      width: 80px;
      height: 80px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--color-accent-gradient);
      border-radius: var(--radius-xl);
      color: white;
      margin-bottom: var(--space-lg);
      box-shadow: var(--shadow-glow);
    }

    .empty-state h2 {
      font-size: var(--font-size-xl);
      font-weight: 600;
      margin-bottom: var(--space-sm);
    }

    .empty-state p {
      font-size: var(--font-size-sm);
      color: var(--color-text-secondary);
      max-width: 480px;
      margin-bottom: var(--space-xl);
      line-height: 1.7;
    }

    .suggestion-chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-sm);
      justify-content: center;
    }

    .chip {
      display: flex;
      align-items: center;
      gap: var(--space-sm);
      padding: 10px var(--space-md);
      background: var(--color-surface);
      color: var(--color-text-secondary);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      font-size: var(--font-size-sm);
      transition: all var(--transition-base);
    }

    .chip:hover {
      background: var(--color-surface-hover);
      border-color: var(--color-border-active);
      color: var(--color-text-primary);
      transform: translateY(-1px);
    }

    /* --- Message Row --- */
    .message-row {
      display: flex;
      gap: var(--space-md);
      padding: var(--space-md) var(--space-xl);
      max-width: 800px;
      margin: 0 auto;
      animation: fadeIn 300ms;
    }

    .message-row.user {
      justify-content: flex-start;
    }

    /* --- Avatar --- */
    .avatar {
      width: 32px;
      height: 32px;
      border-radius: var(--radius-md);
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      margin-top: 2px;
    }

    .user-avatar {
      background: var(--color-user-bubble);
      color: var(--color-accent-primary);
      border: 1px solid rgba(124, 77, 255, 0.2);
    }

    .ai-avatar {
      background: var(--color-accent-gradient);
      color: white;
    }

    /* --- Message Content --- */
    .message-content {
      flex: 1;
      min-width: 0;
    }

    .message-header {
      display: flex;
      align-items: center;
      gap: var(--space-sm);
      margin-bottom: 4px;
    }

    .message-role {
      font-size: var(--font-size-sm);
      font-weight: 600;
    }

    .message-meta {
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
    }

    .model-tag {
      padding: 1px 6px;
      background: var(--color-surface);
      border-radius: var(--radius-sm);
      border: 1px solid var(--color-border);
    }

    .message-body {
      font-size: var(--font-size-base);
      line-height: 1.75;
      color: var(--color-text-primary);
      word-wrap: break-word;
      overflow-wrap: break-word;
    }

    .message-body :first-child {
      margin-top: 0;
    }

    /* --- Typing Indicator --- */
    .typing-indicator {
      display: flex;
      gap: 4px;
      padding: var(--space-sm) 0;
    }

    .typing-indicator span {
      width: 6px;
      height: 6px;
      background: var(--color-text-muted);
      border-radius: 50%;
      animation: typingDot 1.4s infinite;
    }

    .typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
    .typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

    /* --- RAG Context --- */
    .rag-drawer {
      margin-top: var(--space-sm);
    }

    .rag-toggle {
      display: flex;
      align-items: center;
      gap: var(--space-xs);
      padding: 6px 10px;
      background: rgba(0, 230, 118, 0.06);
      color: var(--color-success);
      border-radius: var(--radius-md);
      font-size: var(--font-size-xs);
      border: 1px solid rgba(0, 230, 118, 0.15);
    }

    .rag-toggle:hover {
      background: rgba(0, 230, 118, 0.1);
    }

    .rag-toggle svg:last-child {
      transition: transform var(--transition-fast);
    }

    .rag-context-list {
      margin-top: var(--space-sm);
      display: flex;
      flex-direction: column;
      gap: var(--space-sm);
      animation: slideInUp 200ms;
    }

    .rag-chunk {
      padding: var(--space-sm) var(--space-md);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }

    .rag-chunk-header {
      display: flex;
      justify-content: space-between;
      margin-bottom: 4px;
    }

    .rag-score {
      font-size: var(--font-size-xs);
      color: var(--color-success);
      font-weight: 500;
    }

    .rag-doc {
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
    }

    .rag-chunk-text {
      font-size: var(--font-size-xs);
      color: var(--color-text-secondary);
      line-height: 1.6;
      max-height: 80px;
      overflow: hidden;
    }

    /* --- Guardrail Badge --- */
    .guardrail-badge {
      display: inline-flex;
      align-items: center;
      gap: var(--space-xs);
      margin-top: var(--space-sm);
      padding: 4px 10px;
      background: rgba(64, 196, 255, 0.06);
      color: var(--color-info);
      border: 1px solid rgba(64, 196, 255, 0.15);
      border-radius: var(--radius-md);
      font-size: var(--font-size-xs);
    }

    /* --- Input Area --- */
    .input-area {
      padding: var(--space-md) var(--space-xl);
      padding-top: 0;
      max-width: 800px;
      margin: 0 auto;
      width: 100%;
    }

    .input-wrapper {
      display: flex;
      align-items: flex-end;
      gap: var(--space-sm);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      padding: var(--space-xs) var(--space-sm);
      transition: border-color var(--transition-fast);
    }

    .input-wrapper:focus-within {
      border-color: var(--color-accent-primary);
      box-shadow: 0 0 0 3px var(--color-accent-glow);
    }

    .message-input {
      flex: 1;
      background: transparent;
      color: var(--color-text-primary);
      font-size: var(--font-size-base);
      padding: 10px var(--space-sm);
      resize: none;
      line-height: 1.5;
      max-height: 120px;
      overflow-y: auto;
    }

    .message-input::placeholder {
      color: var(--color-text-muted);
    }

    .message-input:disabled {
      opacity: 0.5;
    }

    .send-btn {
      width: 38px;
      height: 38px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--color-surface-hover);
      color: var(--color-text-muted);
      border-radius: var(--radius-md);
      flex-shrink: 0;
      transition: all var(--transition-base);
    }

    .send-btn.active {
      background: var(--color-accent-gradient);
      color: white;
      box-shadow: var(--shadow-glow);
    }

    .send-btn:disabled {
      cursor: not-allowed;
      opacity: 0.5;
    }

    .spinner {
      width: 16px;
      height: 16px;
      border: 2px solid rgba(255,255,255,0.2);
      border-top-color: white;
      border-radius: 50%;
      animation: spin 0.6s linear infinite;
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }

    .input-hint {
      text-align: center;
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
      margin-top: var(--space-sm);
      padding-bottom: var(--space-sm);
    }

    @media (max-width: 768px) {
      .message-row {
        padding: var(--space-sm) var(--space-md);
      }
      .input-area {
        padding: var(--space-sm) var(--space-md);
      }
      .suggestion-chips {
        flex-direction: column;
      }
    }
  `],
})
export class ChatWindowComponent implements OnChanges, AfterViewChecked {
  @Input() sessionId: string | null = null;
  @Input() enableRag = true;
  @Input() enableGuardrails = true;
  @Input() selectedModel = 'llama3.2';
  @Output() sessionCreated = new EventEmitter<string>();
  @Output() toggleSettings = new EventEmitter<void>();

  @ViewChild('messagesContainer') messagesContainer!: ElementRef;
  @ViewChild('messageInput') messageInput!: ElementRef;

  messages: ChatMessage[] = [];
  inputText = '';
  isLoading = false;
  showUpload = false;
  dragActive = false;
  uploadStatus = '';
  uploadSuccess = false;
  expandedRag: Record<number, boolean> = {};

  private shouldScroll = false;
  private abortFn: (() => void) | null = null;

  constructor(private api: ApiService) {}

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['sessionId']) {
      if (this.sessionId) {
        this.loadSession(this.sessionId);
      } else {
        this.messages = [];
      }
    }
  }

  ngAfterViewChecked(): void {
    if (this.shouldScroll) {
      this.scrollToBottom();
      this.shouldScroll = false;
    }
  }

  loadSession(sessionId: string): void {
    this.api.getSessionMessages(sessionId).subscribe({
      next: (res) => {
        this.messages = res.messages || [];
        this.shouldScroll = true;
      },
      error: () => {
        this.messages = [];
      },
    });
  }

  sendSuggestion(text: string): void {
    this.inputText = text;
    this.sendMessage();
  }

  sendMessage(): void {
    const text = this.inputText.trim();
    if (!text || this.isLoading) return;

    // Add user message
    this.messages.push({ role: 'user', content: text });
    this.inputText = '';
    this.isLoading = true;
    this.shouldScroll = true;

    // Add placeholder for streaming response
    const assistantMsg: ChatMessage = {
      role: 'assistant',
      content: '',
      isStreaming: true,
    };
    this.messages.push(assistantMsg);

    const { messages$, abort } = this.api.sendMessageStream({
      message: text,
      session_id: this.sessionId,
      model: this.selectedModel,
      enable_rag: this.enableRag,
      enable_guardrails: this.enableGuardrails,
      stream: true,
    });

    this.abortFn = abort;

    messages$.subscribe({
      next: (chunk) => {
        if (chunk.delta) {
          assistantMsg.content += chunk.delta;
          this.shouldScroll = true;
        }
        if (chunk.rag_context) {
          assistantMsg.rag_context = chunk.rag_context;
        }
        if (chunk.done) {
          assistantMsg.isStreaming = false;
          assistantMsg.latency_ms = chunk.latency_ms;
          assistantMsg.model_used = chunk.model_used;
          assistantMsg.guardrails_applied = chunk.guardrails_applied;
          if (chunk.session_id && !this.sessionId) {
            this.sessionId = chunk.session_id;
            this.sessionCreated.emit(chunk.session_id);
          }
        }
      },
      error: (err) => {
        assistantMsg.isStreaming = false;
        assistantMsg.content = assistantMsg.content || `Error: ${err.message || 'Connection failed. Is the backend running?'}`;
        this.isLoading = false;
        this.shouldScroll = true;
      },
      complete: () => {
        assistantMsg.isStreaming = false;
        this.isLoading = false;
        this.abortFn = null;
        this.shouldScroll = true;
      },
    });
  }

  onKeyDown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.sendMessage();
    }
  }

  // --- File Upload ---
  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.dragActive = true;
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragActive = false;
    const files = event.dataTransfer?.files;
    if (files && files.length > 0) {
      this.uploadFile(files[0]);
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files.length > 0) {
      this.uploadFile(input.files[0]);
    }
  }

  uploadFile(file: File): void {
    this.uploadStatus = `Uploading ${file.name}...`;
    this.uploadSuccess = false;

    this.api.uploadDocument(file).subscribe({
      next: (res) => {
        this.uploadStatus = `✓ ${res.filename} ingested — ${res.chunk_count} chunks created`;
        this.uploadSuccess = true;
      },
      error: (err) => {
        this.uploadStatus = `✗ Upload failed: ${err.error?.detail || err.message}`;
        this.uploadSuccess = false;
      },
    });
  }

  // --- Helpers ---
  formatContent(content: string): string {
    if (!content) return '';
    // Basic markdown-style formatting
    let html = content
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/`([^`]+)`/g, '<code style="background:rgba(124,77,255,0.1);padding:1px 5px;border-radius:4px;font-size:0.85em;">$1</code>')
      .replace(/\n/g, '<br>');
    return html;
  }

  toggleRagContext(index: number): void {
    this.expandedRag[index] = !this.expandedRag[index];
  }

  trackMessage(index: number, msg: ChatMessage): number {
    return index;
  }

  private scrollToBottom(): void {
    try {
      const el = this.messagesContainer?.nativeElement;
      if (el) {
        el.scrollTop = el.scrollHeight;
      }
    } catch {}
  }
}
