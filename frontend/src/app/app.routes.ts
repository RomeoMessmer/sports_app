import { Routes } from '@angular/router';
import { adminGuard } from './services/admin-guard';
import { authGuard } from './services/auth-guard';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./pages/home/home').then((m) => m.HomeComponent),
  },
  {
    path: 'login',
    loadComponent: () => import('./pages/login/login').then((m) => m.Login),
  },
  {
    path: 'register',
    loadComponent: () => import('./pages/register/register').then((m) => m.Register),
  },
  {
    path: 'rules',
    loadComponent: () => import('./pages/rules/rules').then((m) => m.Rules),
  },
  {
    path: 'impressum',
    loadComponent: () => import('./pages/imprint/imprint').then((m) => m.Imprint),
  },
  {
    path: 'datenschutz',
    loadComponent: () => import('./pages/privacy/privacy').then((m) => m.Privacy),
  },
  {
    path: 'groups',
    loadComponent: () => import('./pages/groups/groups').then((m) => m.Groups),
  },
  {
    path: 'groups/new',
    loadComponent: () => import('./pages/new-group/new-group').then((m) => m.NewGroup),
  },
  {
    path: 'groups/:id',
    loadComponent: () =>
      import('./pages/group-detail/group-detail').then((m) => m.GroupDetailComponent),
  },
  {
    path: 'groups/:id/make_guess',
    loadComponent: () => import('./pages/make-guess/make-guess').then((m) => m.MakeGuess),
  },
  {
    path: 'groups/:id/season',
    loadComponent: () =>
      import('./pages/season-comparison/season-comparison').then((m) => m.SeasonComparison),
  },
  {
    path: 'groups/:id/statistics',
    loadComponent: () => import('./pages/statistics/statistics').then((m) => m.Statistics),
  },
  {
    // Einladungslink: öffnet direkt den Beitrittsdialog der Gruppe
    path: 'groups/:id/join',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/join-group/join-group').then((m) => m.JoinGroup),
  },
  {
    path: 'all_groups',
    loadComponent: () => import('./pages/join-group/join-group').then((m) => m.JoinGroup),
  },
  {
    path: 'standings',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/ranking/ranking').then((m) => m.RankingPage),
  },
  {
    path: 'password',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./pages/change-password/change-password').then((m) => m.ChangePassword),
  },
  {
    path: 'admin',
    canActivate: [adminGuard],
    loadComponent: () => import('./pages/admin/admin').then((m) => m.Admin),
  },
];
