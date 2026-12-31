# Care Loop web

Patient app shell. The chart in `src/data/demo.ts` is synthetic demo data. It is not medical advice and it is not a clinical recommendation.

## Run

From this directory:

```bash
npm install
npm run dev
```

Vite prints a local URL, usually http://localhost:5173.

`src/data/demo.ts` holds the mock chart. `src/lib/familyUpdate.ts` reads the family update from the API and holds the labelled sample shown when the API is down. Its clock is fixed at 15 November 2026 (`todayIso`), so the screens do not follow the computer's date. `/` and `/for-curafamily` are public pages outside the app shell. `AppShell` holds the rest, and unknown paths go to `/`. The shell already pads the page region.

Colours and fonts are tokens in `src/index.css`. Fonts are bundled, so the page makes no request to a font service. `components/ui/basis.tsx` holds the four evidence labels.
