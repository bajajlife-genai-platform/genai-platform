import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { SidebarComponent } from './components/sidebar/sidebar.component';
import { ChatWindowComponent } from './components/chat-window/chat-window.component';
import { SettingsPanelComponent } from './components/settings-panel/settings-panel.component';
import { ApiService, ChatSession } from './services/api.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, SidebarComponent, ChatWindowComponent, SettingsPanelComponent],
  template: `
    <div class="app-container">
      <!-- Ambient Background -->
      <div class="ambient-bg">
        <div class="orb orb-1"></div>
        <div class="orb orb-2"></div>
        <div class="orb orb-3"></div>
      </div>

      <!-- Sidebar -->
      <app-sidebar
        [sessions]="sessions"
        [activeSessionId]="activeSessionId"
        [sidebarOpen]="sidebarOpen"
        (newChat)="onNewChat()"
        (selectSession)="onSelectSession($event)"
        (toggleSidebar)="sidebarOpen = !sidebarOpen"
      ></app-sidebar>

      <!-- Main Content -->
      <main class="main-content" [class.sidebar-collapsed]="!sidebarOpen">
        <app-chat-window
          [sessionId]="activeSessionId"
          [enableRag]="enableRag"
          [enableGuardrails]="enableGuardrails"
          [selectedModel]="selectedModel"
          (sessionCreated)="onSessionCreated($event)"
          (toggleSettings)="settingsOpen = !settingsOpen"
        ></app-chat-window>
      </main>

      <!-- Settings Panel -->
      <app-settings-panel
        *ngIf="settingsOpen"
        [enableRag]="enableRag"
        [enableGuardrails]="enableGuardrails"
        [selectedModel]="selectedModel"
        (enableRagChange)="enableRag = $event"
        (enableGuardrailsChange)="enableGuardrails = $event"
        (selectedModelChange)="selectedModel = $event"
        (close)="settingsOpen = false"
      ></app-settings-panel>
    </div>
  `,
  styles: [`
    .app-container {
      display: flex;
      height: 100vh;
      width: 100vw;
      position: relative;
      overflow: hidden;
    }

    /* --- Ambient Background Orbs --- */
    .ambient-bg {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 0;
      overflow: hidden;
    }

    .orb {
      position: absolute;
      border-radius: 50%;
      filter: blur(100px);
      opacity: 0.15;
      animation: orbFloat 20s ease-in-out infinite;
    }

    .orb-1 {
      width: 500px;
      height: 500px;
      background: var(--color-accent-primary);
      top: -15%;
      left: -10%;
      animation-delay: 0s;
    }

    .orb-2 {
      width: 400px;
      height: 400px;
      background: var(--color-accent-secondary);
      bottom: -10%;
      right: -5%;
      animation-delay: -7s;
    }

    .orb-3 {
      width: 300px;
      height: 300px;
      background: #448aff;
      top: 50%;
      left: 50%;
      animation-delay: -14s;
    }

    @keyframes orbFloat {
      0%, 100% { transform: translate(0, 0) scale(1); }
      25% { transform: translate(30px, -30px) scale(1.05); }
      50% { transform: translate(-20px, 20px) scale(0.95); }
      75% { transform: translate(15px, 10px) scale(1.02); }
    }

    .main-content {
      flex: 1;
      display: flex;
      flex-direction: column;
      position: relative;
      z-index: 1;
      margin-left: var(--sidebar-width);
      transition: margin-left var(--transition-base);
    }

    .main-content.sidebar-collapsed {
      margin-left: 0;
    }

    @media (max-width: 768px) {
      .main-content {
        margin-left: 0;
      }
    }
  `],
})
export class AppComponent {
  sessions: ChatSession[] = [];
  activeSessionId: string | null = null;
  sidebarOpen = true;
  settingsOpen = false;

  enableRag = true;
  enableGuardrails = true;
  selectedModel = 'llama3.2';

  constructor(private api: ApiService) {}

  onNewChat(): void {
    this.activeSessionId = null;
  }

  onSelectSession(sessionId: string): void {
    this.activeSessionId = sessionId;
  }

  onSessionCreated(sessionId: string): void {
    this.activeSessionId = sessionId;
    // Refresh sessions list
    this.api.getSessions().subscribe({
      next: (res) => { this.sessions = res.sessions || []; },
      error: () => {},
    });
  }

  ngOnInit(): void {
    this.api.getSessions().subscribe({
      next: (res) => { this.sessions = res.sessions || []; },
      error: () => {},
    });
  }
}
