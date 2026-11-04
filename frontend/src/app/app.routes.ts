import { Routes } from '@angular/router';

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
    path: 'all_groups',
    loadComponent: () => import('./pages/join-group/join-group').then((m) => m.JoinGroup),
  },
];
