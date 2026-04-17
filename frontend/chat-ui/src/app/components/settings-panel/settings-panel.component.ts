import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-settings-panel',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="settings-overlay" (click)="close.emit()"></div>
    <div class="settings-panel">
      <div class="settings-header">
        <h3>Settings</h3>
        <button class="close-btn" (click)="close.emit()">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"/>
            <line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div class="settings-body">
        <!-- Model Selection -->
        <div class="setting-group">
          <label class="setting-label">Model</label>
          <select
            class="setting-select"
            [ngModel]="selectedModel"
            (ngModelChange)="selectedModelChange.emit($event)"
            id="model-select"
          >
            <option value="llama3.2">Llama 3.2</option>
            <option value="mistral">Mistral</option>
            <option value="gemma2">Gemma 2</option>
            <option value="qwen2.5">Qwen 2.5</option>
          </select>
        </div>

        <!-- RAG Toggle -->
        <div class="setting-group">
          <div class="setting-row">
            <div>
              <label class="setting-label">RAG (Retrieval)</label>
              <p class="setting-desc">Search uploaded documents for relevant context</p>
            </div>
            <label class="toggle">
              <input
                type="checkbox"
                [checked]="enableRag"
                (change)="enableRagChange.emit(!enableRag)"
                id="rag-toggle"
              >
              <span class="toggle-slider"></span>
            </label>
          </div>
        </div>

        <!-- Guardrails Toggle -->
        <div class="setting-group">
          <div class="setting-row">
            <div>
              <label class="setting-label">Guardrails</label>
              <p class="setting-desc">Enable input/output safety validation</p>
            </div>
            <label class="toggle">
              <input
                type="checkbox"
                [checked]="enableGuardrails"
                (change)="enableGuardrailsChange.emit(!enableGuardrails)"
                id="guardrails-toggle"
              >
              <span class="toggle-slider"></span>
            </label>
          </div>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .settings-overlay {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.5);
      z-index: 200;
      backdrop-filter: blur(4px);
      animation: fadeIn 200ms;
    }

    @keyframes fadeIn {
      from { opacity: 0; }
      to { opacity: 1; }
    }

    .settings-panel {
      position: fixed;
      right: 0;
      top: 0;
      height: 100vh;
      width: 340px;
      background: var(--color-bg-secondary);
      border-left: 1px solid var(--color-border);
      z-index: 201;
      display: flex;
      flex-direction: column;
      animation: slideIn 250ms cubic-bezier(0.4, 0, 0.2, 1);
      box-shadow: var(--shadow-lg);
    }

    @keyframes slideIn {
      from { transform: translateX(100%); }
      to { transform: translateX(0); }
    }

    .settings-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: var(--space-md) var(--space-lg);
      border-bottom: 1px solid var(--color-border);
    }

    .settings-header h3 {
      font-size: var(--font-size-md);
      font-weight: 600;
    }

    .close-btn {
      width: 32px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: transparent;
      color: var(--color-text-secondary);
      border-radius: var(--radius-sm);
    }

    .close-btn:hover {
      background: var(--color-surface-hover);
      color: var(--color-text-primary);
    }

    .settings-body {
      padding: var(--space-lg);
      flex: 1;
      overflow-y: auto;
    }

    .setting-group {
      margin-bottom: var(--space-lg);
    }

    .setting-label {
      font-size: var(--font-size-sm);
      font-weight: 500;
      color: var(--color-text-primary);
      display: block;
      margin-bottom: var(--space-sm);
    }

    .setting-desc {
      font-size: var(--font-size-xs);
      color: var(--color-text-muted);
      margin-top: 2px;
    }

    .setting-select {
      width: 100%;
      padding: 10px 12px;
      background: var(--color-surface);
      color: var(--color-text-primary);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: var(--font-size-sm);
      font-family: var(--font-family);
      cursor: pointer;
      transition: border-color var(--transition-fast);
      appearance: none;
      -webkit-appearance: none;
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%239a9ab5' stroke-width='2'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");
      background-repeat: no-repeat;
      background-position: right 12px center;
    }

    .setting-select:focus {
      border-color: var(--color-accent-primary);
    }

    .setting-select option {
      background: var(--color-bg-secondary);
      color: var(--color-text-primary);
    }

    .setting-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-md);
    }

    /* Toggle Switch */
    .toggle {
      position: relative;
      display: inline-block;
      width: 44px;
      height: 24px;
      flex-shrink: 0;
    }

    .toggle input {
      opacity: 0;
      width: 0;
      height: 0;
    }

    .toggle-slider {
      position: absolute;
      cursor: pointer;
      inset: 0;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-full);
      transition: all var(--transition-base);
    }

    .toggle-slider::before {
      content: '';
      position: absolute;
      height: 18px;
      width: 18px;
      left: 2px;
      bottom: 2px;
      background: var(--color-text-muted);
      border-radius: 50%;
      transition: all var(--transition-base);
    }

    .toggle input:checked + .toggle-slider {
      background: var(--color-accent-primary);
      border-color: var(--color-accent-primary);
    }

    .toggle input:checked + .toggle-slider::before {
      transform: translateX(20px);
      background: white;
    }
  `],
})
export class SettingsPanelComponent {
  @Input() enableRag = true;
  @Input() enableGuardrails = true;
  @Input() selectedModel = 'llama3.2';

  @Output() enableRagChange = new EventEmitter<boolean>();
  @Output() enableGuardrailsChange = new EventEmitter<boolean>();
  @Output() selectedModelChange = new EventEmitter<string>();
  @Output() close = new EventEmitter<void>();
}
