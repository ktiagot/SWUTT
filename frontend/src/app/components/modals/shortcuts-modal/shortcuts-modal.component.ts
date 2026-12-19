import { Component, EventEmitter, HostListener, Output } from '@angular/core';
import { NgFor, NgIf, NgTemplateOutlet } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';

/** One shortcut: the keys pressed together (literal or i18n key) and what it does. */
export interface Shortcut {
  keys: string[];
  action: string;
  /** Alternative combination shown after "ou"/"or" (e.g. Alt + Q). */
  altKeys?: string[];
}

/**
 * Lists the match hotkeys (see InputService) and the mouse controls of the
 * base damage header. Closes with the X, a click outside the box or Esc.
 */
@Component({
  selector: 'app-shortcuts-modal',
  standalone: true,
  imports: [NgFor, NgIf, NgTemplateOutlet, TranslatePipe],
  templateUrl: './shortcuts-modal.component.html',
})
export class ShortcutsModalComponent {
  @Output() closed = new EventEmitter<void>();

  readonly keyboard: Shortcut[] = [
    { keys: ['components.shortcuts.keys.space'], action: 'components.shortcuts.actions.passTurn' },
    { keys: ['↑'], action: 'components.shortcuts.actions.addDamage' },
    { keys: ['↓'], action: 'components.shortcuts.actions.removeDamage' },
    { keys: ['Ctrl', 'Q'], altKeys: ['Alt', 'Q'], action: 'components.shortcuts.actions.searchCards' },
    { keys: ['components.shortcuts.keys.anyLetter'], action: 'components.shortcuts.actions.typeToSearch' },
    { keys: ['Esc'], action: 'components.shortcuts.actions.close' },
  ];

  readonly mouse: Shortcut[] = [
    { keys: ['components.shortcuts.keys.wheel'], action: 'components.shortcuts.actions.wheelDamage' },
    { keys: ['Shift', 'components.shortcuts.keys.click'], action: 'components.shortcuts.actions.shiftClick' },
  ];

  @HostListener('document:keydown.escape')
  close(): void {
    this.closed.emit();
  }
}
