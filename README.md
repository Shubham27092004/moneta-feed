# Moneta GitHub Pages feed

This folder is a standalone GitHub repository template. GitHub Actions runs
Python and yfinance daily at 4:00 PM India time (10:30 UTC), publishes JSON to
GitHub Pages, and serves it to the Moneta Android app. Scheduled runs can be
delayed. Prices are the latest available daily bars, not a live stream.

## Set up

1. Create an empty public GitHub repository, for example moneta-feed.
   GitHub Free supports Pages on public repositories. Public repositories
   expose the files and published quotes to everyone. Check Yahoo's data
   terms before publishing market data.
2. Copy the contents of this folder into the repository root, including
   .github/workflows/publish.yml. The root must contain symbols.json,
   generate.py, provider.py and requirements.txt.
3. Open Settings > Pages > Build and deployment and choose GitHub Actions
   as the source.
4. Open Actions > Publish Moneta market feed > Run workflow. Wait for the
   run to finish. If the first automatic run happened before Pages was
   enabled, run it again manually.
5. Open the Pages URL shown in the deployment, for example
   https://USERNAME.github.io/moneta-feed/feed.json . Check that it contains
   the stock list and quotes. A quote may be null if Yahoo has no data.
6. Install Moneta.apk. In Settings > GitHub Pages market feed > Edit feed URL,
   enter https://USERNAME.github.io/moneta-feed/ and save. Tap Test feed.
   Add a stock using its company name or symbol. The app checks for updates
   while open and online and keeps saved prices available offline.

## Upload with Git

Open PowerShell in the extracted folder containing symbols.json.
Replace USERNAME with your GitHub username and use your repository URL.

    git init
    git add .
    git commit -m "Add Moneta market feed"
    git branch -M main
    git remote add origin https://github.com/USERNAME/moneta-feed.git
    git push -u origin main

Git may ask you to sign in through your browser. If the repository already
contains files, clone it with GitHub Desktop first and copy these files into
that clone before committing and pushing.

## Add stocks

Edit symbols.json in GitHub and commit the change to the default branch.
The workflow runs again when the list changes. Use the exchange's base
symbol without the .NS or .BO suffix, for example

    { "name": "Infosys Limited", "symbol": "INFY", "exchange": "NSE" }

For BSE use "exchange": "BSE". The publisher adds the Yahoo suffix.
Search in the app covers only this list. Stocks outside the list can still be
entered manually with manual prices. Company details are available when
Yahoo returns them.

## Troubleshooting

- No workflow in Actions means the workflow file may be missing or Actions
  may be disabled. Check .github/workflows/publish.yml on the default branch.
- A Pages deployment failure may mean Pages has not been set to GitHub Actions.
- If a price is missing, inspect the workflow log and verify the Yahoo ticker.
  On failure the publisher tries to retain the previous published quote.
  The quote's date and updatedAt remain the original values.
- If the feed URL returns 404, wait for a successful deployment and use
  the Pages URL shown in the deployment.
- Scheduled workflows can be disabled after prolonged repository inactivity.
  Run the workflow manually or re-enable it in Actions.
- The phone needs internet to download new prices. Profiles and financial
  records stay on the phone. Export a backup before replacing or uninstalling
  the app. Manual prices remain available offline.

The feed is for personal use. Yahoo may delay, limit or reject requests.
GitHub Actions and Pages usage is subject to GitHub's current limits.
