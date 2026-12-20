import { Component, OnInit } from '@angular/core';
import { NgFor } from '@angular/common';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { SiteFooterComponent } from '../../site-footer/site-footer.component';

/** Home: what Cantina SWU is, its features and the way into the rooms (/join). */
@Component({
  selector: 'app-landing',
  standalone: true,
  imports: [NgFor, RouterLink, TranslatePipe, SiteFooterComponent],
  templateUrl: './landing.component.html',
})
export class LandingComponent implements OnInit {
  /** Feature keys under "landing.features.*" (title + text). */
  readonly features = ['video', 'recognition', 'history', 'keywords', 'header', 'rooms', 'formats', 'camera'];

  constructor(
    private title: Title,
    private route: ActivatedRoute,
    private router: Router,
  ) {}

  ngOnInit(): void {
    // Invite links from when the rooms page lived at "/" (/?id=<room>)
    const roomId = this.route.snapshot.queryParamMap.get('id');
    if (roomId) {
      this.router.navigate(['/join'], { queryParams: { id: roomId }, replaceUrl: true });
      return;
    }
    this.title.setTitle('Cantina SWU - Jogue Star Wars Unlimited remotamente');
  }
}
