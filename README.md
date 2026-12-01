# Global MEAL Jobs Portal

A public, mobile-friendly MEAL jobs discovery board with scheduled RSS/API collection and GitHub Pages deployment.

## Features
- MEAL / M&E / MEL / accountability / learning / programme quality / research vacancy discovery.
- Bangladesh priority alongside worldwide opportunities.
- Search and filters; links to original publishers.
- GitHub Actions collection every six hours.

## Publish with GitHub Pages
1. Open repository Settings → Pages.
2. Set **Build and deployment → Source** to **GitHub Actions**.
3. Open Actions and run **Update MEAL jobs and publish site** once.
4. After a successful run, the live URL appears in Settings → Pages. Expected URL: https://jahangir47-ai.github.io/global-meal-jobs/

## Data coverage and accuracy
This is an independent discovery portal, not an employer or recruiter. It only collects from configured accessible feeds and sources permitting reuse. Feed availability, access and terms can change. Keyword matching may miss relevant roles or include false positives; applicants must verify each vacancy and deadline at its original source.

ReliefWeb's API requires an approved appname. Request one at https://apidoc.reliefweb.int/ and add it under Settings → Secrets and variables → Actions as `RELIEFWEB_APPNAME`. Documentation: https://apidoc.reliefweb.int/read/resources/jobs/ .

Edit `config/sources.json` to add public RSS/Atom feeds where automated reuse is permitted. Do not scrape sources that prohibit it.
