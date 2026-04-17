import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ChatSession } from '../../services/api.service';

@Component({
  selector: 'app-sidebar',
  standalone: true,
  imports: [CommonModule],
  template: `
    <aside class="sidebar" [class.open]="sidebarOpen">
      <!-- Header -->
      <div class="sidebar-header">
        <div class="brand">
          <div class="brand-icon">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>
          <span class="brand-text">GenAI Platform</span>
        </div>
        <button class="toggle-btn" (click)="toggleSidebar.emit()" title="Toggle sidebar">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="3" y1="6" x2="21" y2="6"/>
            <line x1="3" y1="12" x2="21" y2="12"/>
            <line x1="3" y1="18" x2="21" y2="18"/>
          </svg>
        </button>
      </div>

      <!-- New Chat Button -->
      <button class="new-chat-btn" (click)="newChat.emit()" id="new-chat-btn">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="12" y1="5" x2="12" y2="19"/>
          <line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
        <span>New Chat</span>
      </button>

      <!-- Sessions List -->
      <div class="sessions-list">
        <div class="sessions-label">Recent Conversations</div>
        <div
          *ngFor="let session of sessions; trackBy: trackSession"
          class="session-item"
          [class.active]="session.id === activeSessionId"
          (click)="selectSession.emit(session.id)"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
          </svg>
          <div class="session-info">
            <span class="session-title">{{ session.title || 'New Chat' }}</span>
            <span class="session-preview">{{ session.last_message || 'No messages yet' }}</span>
          </div>
        </div>

        <div *ngIf="sessions.length === 0" class="empty-sessions">
          <p>No conversations yet</p>
          <p class="subtle">Start a new chat to begin</p>
        </div>
      </div>

      <!-- Footer -->
      <div class="sidebar-footer">
        <div class="status-indicator">
          <span class="status-dot"></span>
          <span>System Online</span>
        </div>
      </div>
    </aside>
  `,
  styles: [`
    .sidebar {
      width: var(--sidebar-width);
      height: 100vh;
      background: var(--color-bg-secondary);
      border-right: 1px solid var(--color-border);
      display: flex;
      flex-direction: column;
      position: fixed;
      left: 0;
      top: 0;
      z-index: 100;
      transition: transform var(--transition-base);
      backdrop-filter: blur(20px);
    }

    .sidebar:not(.open) {
      transform: translateX(-100%);
    }

    .sidebar-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: var(--space-md) var(--space-md);
      border-bottom: 1px solid var(--color-border);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: var(--space-sm);
    }

    .brand-icon {
      width: 34px;
      height: 34px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--color-accent-gradient);
      border-radius: var(--radius-md);
      color: white;
    }

    .brand-text {
      font-weight: 600;
      font-size: var(--font-size-base);
      color: var(--color-text-primary);
    }

    .toggle-btn {
      width: 32px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: transparent;
      color: var(--color-text-secondary);
      border-radius: var(--radius-sm);
    }

    .toggle-btn:hover {
      background: var(--color-surface-hover);
      color: var(--color-text-primary);
    }

    .new-chat-btn {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: var(--space-sm);
      margin: var(--space-md);
      padding: 10px var(--space-md);
      background: var(--color-accent-gradient);
      color: white;
      border-radius: var(--radius-md);
      font-size: var(--font-size-sm);
      font-weight: 500;
      transition: all var(--transition-base);
    }

    .new-chat-btn:hover {
      transform: translateY(-1px);
      box-shadow: var(--shadow-glow);
    }

    .sessions-list {
      flex: 1;
      overflow-y: auto;
      padding: 0 var(--space-sm);
    }

    .sessions-label {
      padding: var(--space-sm) var(--space-sm);
      font-size: var(--font-size-xs);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--color-text-muted);
      font-weight: 600;
    }

    .session-item {
      display: flex;
      align-items: flex-start;
      gap: var(--space-sm);
      padding: 10px var(--space-sm);
      border-radius: var(--radius-md);
      cursor: pointer;
      transition: all var(--transition-fast);
      color: var(--color-text-secondary);
      margin-bottom: 2px;
    }

    .session-item:hover {
      background: var(--color-surface-hover);
      color: var(--color-text-primary);
    }

    .session-item.active {
      background: var(--color-accent-glow);
      color: var(--color-text-primary);
      border: 1px solid var(--color-border-active);
    }

    .session-item svg {
      margin-top: 2px;
      flex-shrink: 0;
    }

    .session-info {
      display: flex;
      flex-direction: column;
      min-width: 0;
    }

    .session-title {
      font-size: var(--font-size-sm);
      font-weight: 500;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .session-preview {
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 200px;
    }

    .empty-sessions {
      text-align: center;
      padding: var(--space-xl) var(--space-md);
      color: var(--color-text-muted);
      font-size: var(--font-size-sm);
    }

    .empty-sessions .subtle {
      font-size: var(--font-size-xs);
      margin-top: var(--space-xs);
    }

    .sidebar-footer {
      padding: var(--space-md);
      border-top: 1px solid var(--color-border);
    }

    .status-indicator {
      display: flex;
      align-items: center;
      gap: var(--space-sm);
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
    }

    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--color-success);
      box-shadow: 0 0 6px var(--color-success);
      animation: pulse 2s infinite;
    }

    @media (max-width: 768px) {
      .sidebar {
        box-shadow: var(--shadow-lg);
      }
    }
  `],
})
export class SidebarComponent {
  @Input() sessions: ChatSession[] = [];
  @Input() activeSessionId: string | null = null;
  @Input() sidebarOpen = true;
  @Output() newChat = new EventEmitter<void>();
  @Output() selectSession = new EventEmitter<string>();
  @Output() toggleSidebar = new EventEmitter<void>();

  trackSession(index: number, session: ChatSession): string {
    return session.id;
  }
}
