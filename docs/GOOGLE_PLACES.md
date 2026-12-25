# Connect Google Places

Medibot supports Google Places API (New) from its backend. Set `GOOGLE_PLACES_API_KEY` in `backend/.env` for local use or Render environment variables for deployment. Never put it in frontend files, `VITE_` variables, `.env.example`, GitHub or chat. Without a key the existing OpenStreetMap provider remains available, subject to outages. Once configured, Google is used directly; Google failures are not silently forwarded to another provider.

## Easiest local test: Google's Demo Key

1. Open [Get a Maps Demo Key](https://developers.google.com/maps/demo-key), sign in with an eligible **personal Google account**, and select **Get a Demo Key**.
2. Accept Google's demo terms yourself. This is for prototyping only, not public production. Google currently documents 100 requests per supported API per day without billing details; requests pause when the quota is reached. Eligibility and limits can change. Photos and reviews are unavailable. Medibot does not request them; any missing rating is labelled rather than invented.
3. Copy your key into the existing blank line in the ignored file `backend/.env`:

```dotenv
GOOGLE_PLACES_API_KEY=your_key_here
```

4. Restart the backend as described below. No frontend environment change is needed.

## Standard key for public deployment

1. Open [Google Cloud Console](https://console.cloud.google.com/). Create a project named **Medibot** (or choose an existing project).
2. Link a billing account. Review [current pricing](https://developers.google.com/maps/billing-and-pricing/pricing) first: monthly no-cost caps vary by SKU and billing region. This is pay-as-you-go, not a required subscription, and overages can cost money.
3. Go to **APIs & Services → Library**. Find **Places API (New)** and enable it. This app does not need Maps JavaScript, Routes, Geocoding, legacy Places, or paid AI maps grounding APIs.
4. Go to **APIs & Services → Credentials → Create credentials → API key** (or the Maps key creation screen). Edit the key's **API restrictions**, choose **Restrict key**, and select **Places API (New)**. Save it. Allow a few minutes for changes to apply.
5. This is a server key: website/referrer restrictions do not work for these backend requests. If you have known stable outbound IPs, restrict the key to those IP addresses. For Render, check the service's documented outbound IP ranges in its dashboard. Do not enter `localhost`, your Cloudflare URL, or the visitor's IP as a backend IP restriction. Keep API restrictions enabled and use a dedicated key.
6. In **APIs & Services → Places API (New) → Quotas & System Limits**, review and lower editable request quotas for **SearchNearby** to a small test level. Console labels/quota dimensions can vary. Limits are shared per project; a per-minute quota is not a monthly spending cap. Set billing budgets/alerts too, but alerts do not stop spending. This code requests rating fields (Nearby Search Enterprise SKU), not just the cheaper basic fields; confirm that SKU's free allowance before enabling a public app. Never assume a fixed free number of searches across all projects/regions.
7. Put the key only in `backend/.env` locally and `GOOGLE_PLACES_API_KEY` in Render's **Environment** for deployment. Save/redeploy Render. The Cloudflare frontend needs only its existing `VITE_API_BASE_URL`.

## Restart and test locally

From the project folder in PowerShell, stop the existing backend terminal with Ctrl+C, then:

```powershell
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Leave that terminal open. In another terminal, from the project folder:

```powershell
cd frontend
npm run dev -- --port 5173
```

If the frontend is already running, refresh instead of starting a second copy. Visit `http://127.0.0.1:5173/`, open Find Care. The disclosure should name **Google Maps**. You can also open `http://127.0.0.1:8000/care/config`; it should say `{"provider":"google"}` without revealing the key. It only confirms configuration, not key validity.

Enter Dental pain, choose location, and press Search nearby care. Only coordinates and the broad dental category go to Google; the typed health problem is not forwarded. Named results within 5 km should show available address, rating/count and straight-line distance. Selecting a card shows returned phone/regular hours and directions with its Google place ID. Missing information is labelled. The category match does not establish treatment availability. Check the Google Cloud usage page afterward to confirm the API/SKU used.

## Errors

- **Could not authorize:** verify Places API (New), key's project, billing or Demo Key eligibility, API restrictions and server IP restrictions. Medibot deliberately does not expose Google's raw error text or key to visitors.
- **Quota reached:** check quota/free-demo usage; wait for reset or adjust only after reviewing potential charges.
- **No results:** coverage within 5 km may be sparse. Open the category-specific Google Maps link; an empty response is not a claim that care does not exist.
- **Service unavailable:** request timeout/upstream failure. Maps links still work without an API key.

## Privacy, attribution and implementation

One explicit search makes one Nearby Search POST, with a bounded field mask and no automatic retry that could duplicate billable calls. No search-on-every-keystroke API is used. First-photo metadata is requested with each listing; when available, the first image is loaded lazily through a short-lived signed backend link. Each image lookup is an additional Place Photos request and can incur separate charges on a standard billing-enabled key. Clicking the text details button makes no additional place-data request. Reviews and route-distance calls are not requested. Google responses/photos/names are not cached or stored on the backend or in browser persistent storage; current results only live in page state. Refresh clears them. The search and photo endpoints have request limits, which are not spending caps. Expired photo links require a new search. Restarting the backend invalidates outstanding photo links.

The UI includes Google's official unmodified attribution logo and supplied third-party attributions, along with links to `/privacy.html` and `/terms.html`. The logo is from Google's [official attribution assets](https://developers.google.com/static/maps/documentation/images/Google_Maps_Attribution_Assets.zip). Publish those pages along with the frontend; review them for your deployment's actual behavior and applicable Google/EEA terms. Place data is shown as cards, without a non-Google map. Directions open Google Maps. No scraping is performed.

The user configured a key and live Google dental search was verified using fixed public Delhi coordinates: 20 listings were returned, 13 with ratings in the initial test. A subsequent search requesting photo metadata returned 20 listings and **zero accessible photos** with the current key/sample. Google's Demo Key excludes Place Photos. A standard key with billing and photo access is needed for real Google photos; this project does not enable billing automatically. Missing/failed images show a labelled icon panel, never an invented facility photo. Photo display and author-credit handling were tested with explicitly synthetic fixtures; live photo retrieval has not been verified with a photo-capable key.

Validation: production build and 67 backend tests passed. Of the initial 18 browser checks, 15 passed; the three unavailable-photo checks depended on the developer's live vision configuration. Their capability response was made an explicit test fixture, and all three rechecks passed. Google card/rating/attribution/category/directions checks passed at 1440px, 820px and 390px; card screenshots were inspected. No patient information or actual personal location was sent to Google during testing.

Photo-card update: removed the inline sharing paragraph requested by the user; the behavior remains documented in the linked Privacy page. Cards now have image headers or labelled placeholders, rating badges, straight-line distance chips and stronger details styling. Added short-lived signed photo links, author credits, key-free restricted-host redirects, and no backend photo caching. Production build and 72 backend tests passed. Of 21 browser checks, 18 passed initially; three photo checks had an ambiguous test selector matching both the Google logo and the new photo. After selecting the exact logo name, all three rechecks passed. Screenshots were reviewed at desktop, tablet and mobile widths. Photo-capable live retrieval remains unverified with the current key.

Sources checked December 17, 2026: [Setup](https://developers.google.com/maps/documentation/places/web-service/get-api-key), [Nearby Search fields and SKUs](https://developers.google.com/maps/documentation/places/web-service/nearby-search), [Policies](https://developers.google.com/maps/documentation/places/web-service/policies), [Demo Key](https://developers.google.com/maps/demo-key).
