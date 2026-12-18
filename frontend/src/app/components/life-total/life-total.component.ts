import { NgClass, NgIf, TitleCasePipe } from '@angular/common';
import { Component, Input, AfterViewInit, OnDestroy } from '@angular/core';
import { bootstrapChevronDoubleDown, bootstrapChevronDoubleUp } from '@ng-icons/bootstrap-icons';
import { NgIcon, provideIcons } from '@ng-icons/core';
import { TranslatePipe } from '@ngx-translate/core';
import { InputService } from '../../services/input/input.service';
import { UserInputAction } from '../../interfaces/inputs';
import { WebRTCService } from '../../services/webRTC/web-rtc.service';
import { Subscription } from 'rxjs';
import { TooltipDirective } from '../../directives/tooltip.directive';
import { GameService } from '../../services/game/game.service';
import { IPlayer } from '../../interfaces/IPlayer';
import { GameEvent } from '../../interfaces/IGame';
import { gameCrackedShield, gameEyeTarget } from '@ng-icons/game-icons';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-life-total',
  standalone: true,
  imports: [NgClass, NgIf, TitleCasePipe, TooltipDirective, NgIcon, FormsModule, TranslatePipe],
  templateUrl: './life-total.component.html',
  styleUrl: './life-total.component.css',
  viewProviders: [
    provideIcons({
      bootstrapChevronDoubleUp,
      bootstrapChevronDoubleDown,
      gameCrackedShield,
      gameEyeTarget,
    }),
  ],
})
export class LifeTotalComponent implements AfterViewInit, OnDestroy {
  @Input() player!: IPlayer;
  @Input() modifyCallback!: (amount: number) => void;
  @Input() editable!: boolean;
  @Input() id!: string;

  showTopBar: boolean = true;
  topBarPanelHidden: boolean = false;

  setLifeTotalAmount!: number;

  private inputSubscription!: Subscription;

  constructor(
    private inputService: InputService,
    private webRtc: WebRTCService,
    public gameService: GameService,
  ) {}

  ngAfterViewInit() {
    if (this.editable) {
      this.inputSubscription = this.inputService.subscribe(({ action }: { action: UserInputAction; payload?: any }) => {
        if (action == UserInputAction.ModifyHealth1) {
          this.modifyCallback(1);
        } else if (action == UserInputAction.ModifyHealthMinus1) {
          this.modifyCallback(-1);
        }
      });
    }
  }

  ngOnDestroy(): void {
    if (this.inputSubscription) {
      this.inputSubscription.unsubscribe();
    }
  }

  setToZero = () => {
    this.modifyCallback(-this.player.lifeTotal);
  };

  setLifeTotal = () => {
    const difference: number = this.setLifeTotalAmount - this.player.lifeTotal;
    this.modifyCallback(difference);
  };

  toggleInitiative = () => {
    this.webRtc.sendGameEvent({ event: GameEvent.ToggleInitiative });
  };

  toggleTopBar() {
    this.showTopBar = !this.showTopBar;

    // if showing, immediately unhide the wrapper
    if (this.showTopBar) {
      this.topBarPanelHidden = false;
    }
  }

  onTransitionEnd() {
    // hide wrapper only if we're hiding the sidebar
    if (!this.showTopBar) {
      this.topBarPanelHidden = true;
    }
  }
}
