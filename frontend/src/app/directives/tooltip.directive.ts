import {
  Directive,
  ElementRef,
  HostListener,
  Input,
  OnChanges,
  OnDestroy,
  OnInit,
  Renderer2,
  SimpleChanges,
} from '@angular/core';

type Direction = 'top' | 'bottom' | 'left' | 'right';

/** Space kept between the tooltip and the element, and between the tooltip and the window edge. */
const GAP = 6;
const EDGE = 8;

/**
 * Hover/focus tooltip. The balloon is appended to <body> with fixed position,
 * so containers with overflow:hidden (the camera tiles) cannot clip it. It
 * flips to the opposite side when there is no room and is kept inside the
 * window.
 */
@Directive({
  selector: '[appTooltip]',
  standalone: true,
})
export class TooltipDirective implements OnInit, OnChanges, OnDestroy {
  @Input('appTooltip') tooltipText!: string;
  @Input() tooltipDirection: Direction = 'top';
  /** Show the tooltip once when the element appears (it hides on the first hover out). */
  @Input() tooltipStartOpen: boolean = false;

  private tip: HTMLElement | null = null;

  constructor(
    private el: ElementRef<HTMLElement>,
    private renderer: Renderer2,
  ) {}

  ngOnInit(): void {
    if (this.tooltipStartOpen && this.tooltipText) {
      // After the first layout, so the element has its final position
      setTimeout(() => this.show());
    }
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['tooltipText'] && this.tip) {
      if (this.tooltipText) {
        this.tip.textContent = this.tooltipText;
        this.position();
      } else {
        this.hide();
      }
    }
  }

  ngOnDestroy(): void {
    this.hide();
  }

  @HostListener('mouseenter')
  @HostListener('focusin')
  show(): void {
    if (!this.tooltipText) return;
    if (!this.tip) {
      const tip = this.renderer.createElement('div') as HTMLElement;
      tip.className =
        'app-tooltip fixed z-[200] pointer-events-none max-w-xs rounded px-2 py-1 text-xs leading-snug ' +
        'bg-neutral text-neutral-content shadow-lg whitespace-normal break-words';
      tip.setAttribute('role', 'tooltip');
      this.renderer.appendChild(document.body, tip);
      this.tip = tip;
    }
    this.tip.textContent = this.tooltipText;
    this.position();
  }

  @HostListener('mouseleave')
  @HostListener('focusout')
  @HostListener('click')
  hide(): void {
    if (this.tip) {
      this.tip.remove();
      this.tip = null;
    }
  }

  /** Place the balloon on the preferred side, flip if it does not fit, then clamp it to the window. */
  private position(): void {
    const tip = this.tip;
    if (!tip) return;
    const host = this.el.nativeElement.getBoundingClientRect();
    // Measure at the top-left first so the width/height are the real ones
    tip.style.left = '0px';
    tip.style.top = '0px';
    const { width, height } = tip.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    const fits: Record<Direction, boolean> = {
      top: host.top - GAP - height >= EDGE,
      bottom: host.bottom + GAP + height <= vh - EDGE,
      left: host.left - GAP - width >= EDGE,
      right: host.right + GAP + width <= vw - EDGE,
    };
    const opposite: Record<Direction, Direction> = { top: 'bottom', bottom: 'top', left: 'right', right: 'left' };
    let side = this.tooltipDirection || 'top';
    if (!fits[side] && fits[opposite[side]]) {
      side = opposite[side];
    }

    let left: number;
    let top: number;
    if (side === 'top' || side === 'bottom') {
      left = host.left + host.width / 2 - width / 2;
      top = side === 'top' ? host.top - GAP - height : host.bottom + GAP;
    } else {
      left = side === 'left' ? host.left - GAP - width : host.right + GAP;
      top = host.top + host.height / 2 - height / 2;
    }

    tip.style.left = `${Math.round(Math.min(Math.max(left, EDGE), vw - width - EDGE))}px`;
    tip.style.top = `${Math.round(Math.min(Math.max(top, EDGE), vh - height - EDGE))}px`;
  }
}
