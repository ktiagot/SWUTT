import { Routes } from '@angular/router';
import { HomeComponent } from './components/pages/home/home.component';
import { LandingComponent } from './components/pages/landing/landing.component';
import { GameComponent } from './components/pages/game/game.component';
import { AiTestComponent } from './components/pages/ai-test/ai-test.component';
import { DashboardComponent } from './components/pages/dashboard/dashboard.component';
import { dashboardGuard } from './guard/dashboard.guard';
import { CheckPasswordComponent } from './components/pages/check-password/check-password.component';
import { VerifyEmailComponent } from './components/pages/verify-email/verify-email.component';
import { ResetPasswordComponent } from './components/pages/reset-password/reset-password.component';
import { UserEditComponent } from './components/pages/user-edit/user-edit.component';

export const routes: Routes = [
  {
    // Home: what the site is, its features, the way into the rooms
    path: '',
    component: LandingComponent,
  },
  {
    // Rooms: list, create and join (invite links: /join?id=<room>)
    path: 'join',
    component: HomeComponent,
  },
  {
    path: 'game',
    component: GameComponent,
  },
  {
    path: 'classify',
    component: AiTestComponent,
  },
  {
    path: 'dev-dashboard',
    component: DashboardComponent,
    canActivate: [dashboardGuard],
  },
  {
    path: 'check-password',
    component: CheckPasswordComponent,
  },
  {
    path: 'verify-email',
    component: VerifyEmailComponent,
  },
  {
    path: 'reset-password',
    component: ResetPasswordComponent,
  },
  {
    path: 'user',
    component: UserEditComponent,
  },
  {
    path: '**',
    redirectTo: '',
  },
];
