import { useEffect, useRef, useState } from "react";
import { MapPin, Navigation, Search, ArrowRight, Building2, Phone, Clock, Star, ChevronRight, X } from "lucide-react";
import { API, request } from "./api";
type Place = {
  id: string;
  name: string;
  address: string;
  distance_km: number;
  lat: number;
  lon: number;
  kind: string;
  phone: string;
  hours: string;
  speciality: string;
  rating?: number | null;
  rating_count?: number;
  business_status?: string;
  maps_url?: string;
  attributions?: { provider: string; providerUri?: string }[];
  photo_path?: string | null;
  photo_authors?: { displayName: string; uri?: string }[];
};
function categoryFor(problem: string) {
  if (/dental|dentist|tooth|teeth|दांत/i.test(problem)) return "dental";
  if (/emergen|fracture|injur|आपात/i.test(problem)) return "hospital";
  return "general";
}
function safeLink(url?: string) {
  if (url?.startsWith("//")) url="https:"+url;
  return url && /^https?:\/\//i.test(url) ? url : undefined;
}
function PlacePhoto({ place, onChoose }: { place: Place; onChoose: () => void }) {
  const [failed,setFailed]=useState(false), [loaded,setLoaded]=useState(false);
  const hasPhoto=Boolean(place.photo_path?.startsWith('/care/photo?') && !failed);
  return <div className="place-photo-wrap">
    <button className="place-photo" onClick={onChoose} aria-haspopup="dialog" aria-label={`View ${place.name} details`}>
      {hasPhoto && <img src={API+place.photo_path} alt={`${place.name} · photo from Google Maps`} loading="lazy" referrerPolicy="no-referrer" onLoad={()=>setLoaded(true)} onError={()=>setFailed(true)} />}
      {(!hasPhoto || !loaded) && <div className="place-photo-placeholder"><Building2 size={38} strokeWidth={1.3}/><span>{hasPhoto ? "Loading photo…" : "No photo available"}</span></div>}
      <span className="place-distance"><Navigation size={13}/>{place.distance_km < 1 ? `${Math.round(place.distance_km*1000)} m` : `${place.distance_km} km`} <small>straight-line</small></span>
    </button>
    {hasPhoto && loaded && (place.photo_authors || []).length>0 && <div className="photo-credit">Photo: {place.photo_authors!.map((a,i)=><span key={i}>{i>0 && ", "}{safeLink(a.uri) ? <a href={safeLink(a.uri)} target="_blank" rel="noopener noreferrer">{a.displayName}</a> : a.displayName}</span>)}</div>}
  </div>;
}
function rating(p: Place) {
  return typeof p.rating === "number" ? `★ ${p.rating.toFixed(1)}${p.rating_count != null ? ` (${p.rating_count})` : ""}` : "Rating not listed";
}
const suggestions = [
  "Headache",
  "Fever",
  "High blood sugar",
  "Fracture or injury",
  "Skin concern",
  "Dental pain",
  "Eye problem",
  "Emergency",
];
export default function CareFinder() {
  const [problem, setProblem] = useState(""),
    [coords, setCoords] = useState(""),
    [places, setPlaces] = useState<Place[]>([]),
    [selected, setSelected] = useState<Place | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [searched, setSearched] = useState(false),
    [provider, setProvider] = useState<"google" | "osm" | null>(null);
  const detailsDialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = detailsDialog.current;
    if (!selected) {
      dialog?.close();
      return;
    }
    if (dialog && !dialog.open) dialog.showModal();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = previousOverflow; };
  }, [selected]);
  useEffect(() => {
    request<{ provider: "google" | "osm" }>("/care/config")
      .then(r => setProvider(r.provider))
      .catch(() => setError("Could not connect to the care service. Refresh to retry, or use Google Maps below."));
  }, []);
  const careCategory = categoryFor(problem);
  const mapQuery = careCategory === "dental" ? "dentist" : careCategory === "hospital" ? "hospital" : "medical clinic";
  const locate = () => {
    setError("");
    if (!navigator.geolocation) {
      setError("Location is not supported here. Enter latitude, longitude instead.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setCoords(
          `${p.coords.latitude.toFixed(5)}, ${p.coords.longitude.toFixed(5)}`,
        ),
      () =>
        setError("Location unavailable. Enter latitude, longitude instead."),
      { timeout: 15000 },
    );
  };
  const search = async () => {
    setError("");
    const parts = coords.split(",").map(Number);
    if (parts.length !== 2 || coords.split(",").some((x) => !x.trim()) || parts.some((x) => !Number.isFinite(x)) || Math.abs(parts[0]) > 90 || Math.abs(parts[1]) > 180) {
      setError("Use your location or enter latitude, longitude.");
      return;
    }
    setBusy(true);
    setPlaces([]);
    setSelected(null);
    setSearched(false);
    try {
      const r = await request<{ places: Place[] }>(
        "/care/nearby?lat=" + parts[0] + "&lon=" + parts[1] + "&category=" + careCategory,
      );
      setPlaces(r.places);
      setSearched(true);
      setSelected(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="care-finder workspace flow-main">
      <div className="care-search-heading">
        <MapPin />
        <div>
          <h2>Find your next step</h2>
          <p>Search places nearby, then choose where to go.</p>
        </div>
      </div>
      <label className="field-label" htmlFor="care-problem">
        What do you need help with?
      </label>
      <div className="care-problem">
        <Search size={20} />
        <input
          id="care-problem"
          list="care-suggestions"
          placeholder="Headache, injury, fever…"
          value={problem}
          onChange={(e) => setProblem(e.target.value)}
        />
        <datalist id="care-suggestions">
          {suggestions.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </datalist>
      </div>
      {problem && (
        <div className="suggestions">
          {suggestions
            .filter((s) => s.toLowerCase().includes(problem.toLowerCase()))
            .slice(0, 4)
            .map((s) => (
              <button key={s} onClick={() => setProblem(s)}>
                {s}
              </button>
            ))}
        </div>
      )}
      {problem && (
        <p className="notice">
          {/(emergen|fracture|injur)/i.test(problem)
            ? "For a serious injury or emergency, seek urgent human care. Nearby hospitals are listed below; treatment availability must be confirmed."
            : /dental/i.test(problem)
              ? "Consider a dental clinic; confirm the service directly."
              : "A general clinic or hospital can be a starting point. Listed places are nearby options, not verified treatment matches."}
        </p>
      )}
      <div className="care-location">
        <label className="field-label">
          Your location
          <input
            aria-label="Coordinates"
            placeholder="Latitude, longitude"
            value={coords}
            onChange={(e) => setCoords(e.target.value)}
          />
        </label>
        <button className="button secondary" onClick={locate}>
          <Navigation size={17} />
          Use my location
        </button>
      </div>
      <button
        className="button primary"
        disabled={!provider || !problem.trim() || !coords.trim() || busy}
        onClick={search}
      >
        {busy ? "Finding nearby places…" : !provider && !error ? "Connecting to care service…" : "Search nearby care"}
        <ArrowRight size={17} />
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="care-results">
      {searched && places.length>0 && <div className="care-results-heading"><div><span className="eyebrow">CARE NEAR YOU</span><h2>{places.length} nearby {places.length === 1 ? "option" : "options"}</h2></div><span className="care-radius">Within 5 km</span></div>}
      {searched && provider === "google" && <img className="maps-attribution" src="/google-maps-attribution.png" alt="Google Maps" />}
      <div className="hospital-grid">
        {places.map((p) => (
          <article
            className={`hospital-card ${selected?.id === p.id ? "selected" : ""}`}
            key={p.id}
          >
            <PlacePhoto place={p} onChoose={()=>setSelected(p)}/>
            <button className="place-card-body" onClick={()=>setSelected(p)} aria-haspopup="dialog" aria-expanded={selected?.id===p.id}>
            <div className="place-card-top"><span className="place-kind">{p.kind}</span><span className="place-rating"><Star size={14} fill="currentColor"/>{typeof p.rating==='number' ? p.rating.toFixed(1) : '—'}{p.rating_count!=null && <small>({p.rating_count})</small>}</span></div>
            <h3>{p.name}</h3>
            <p className="place-address"><MapPin size={15}/><span>{p.address}</span></p>
            <div className="place-card-footer"><span>View place details</span><span className="place-arrow"><ChevronRight size={18}/></span></div>
            </button>
          </article>
        ))}
      </div>
      {searched && !places.length && (
        <p className="notice">
          No named care facilities were returned within 5 km. Try Google Maps
          below; map coverage varies.
        </p>
      )}
      <dialog ref={detailsDialog} className="facility-dialog" aria-labelledby="facility-name" aria-describedby="facility-address"
        onCancel={e=>{e.preventDefault();setSelected(null);}}
        onClick={e=>{if(e.target===e.currentTarget){const r=e.currentTarget.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)setSelected(null);}}}>
      {selected && <>
        <div className="facility-dialog-top"><span>Place details</span><button className="facility-close" aria-label="Close place details" onClick={()=>setSelected(null)} autoFocus><X size={20}/></button></div>
        <article className="facility-detail">
          <div className="facility-heading"><span className="facility-icon"><Building2 size={26}/></span><div><span className="place-kind">{selected.kind}</span><h2 id="facility-name">{selected.name}</h2></div></div>
          <p className="place-address" id="facility-address"><MapPin size={16}/><span>{selected.address}</span></p>
          <div className="facility-highlights"><span><Star size={16}/>{rating(selected)}</span><span><Navigation size={16}/>{selected.distance_km} km · straight-line</span></div>
          <dl>
            <dt><Phone size={15}/>Phone</dt>
            <dd>{selected.phone}</dd>
            <dt><Clock size={15}/>Listed hours</dt>
            <dd>{selected.hours} · not verified</dd>
            <dt>Listed speciality</dt>
            <dd>{selected.speciality}</dd>
            <dt>Rating</dt>
            <dd>{rating(selected)}</dd>
            {selected.business_status && <><dt>Google-listed business status</dt><dd>{selected.business_status} · confirm directly</dd></>}
          </dl>
          <div className="facility-actions">
          <a
            className="button primary"
            target="_blank"
            rel="noopener noreferrer"
            href={`https://www.google.com/maps/dir/?api=1&destination=${selected.lat},${selected.lon}${provider === "google" ? `&destination_place_id=${encodeURIComponent(selected.id)}` : ""}`}
          >
            Directions to this location <Navigation size={17} />
          </a>
          {safeLink(selected.maps_url) && <a className="text-button" href={safeLink(selected.maps_url)} target="_blank" rel="noopener noreferrer">View listing on Google Maps</a>}
          </div>
          {provider === "google" && <img className="maps-attribution" src="/google-maps-attribution.png" alt="Google Maps" />}
          {(selected.attributions || []).map((a,i)=><p className="small-muted" key={i}>{safeLink(a.providerUri) ? <a href={safeLink(a.providerUri)} target="_blank" rel="noopener noreferrer">{a.provider}</a> : a.provider}</p>)}
        </article>
      </>}
      </dialog>
      {provider === "google" && places.flatMap(p => (p.attributions || []).map((a,i) => <p className="small-muted" key={`${p.id}-${i}`}>{safeLink(a.providerUri) ? <a href={safeLink(a.providerUri)} target="_blank" rel="noopener noreferrer">{a.provider}</a> : a.provider}</p>))}
      </div>
      <a
        className={error ? "button primary" : "text-button"}
        target="_blank"
        rel="noopener noreferrer"
        href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapQuery + " near " + coords)}`}
      >
        {error ? `Open nearby ${careCategory === "dental" ? "dentists" : careCategory === "hospital" ? "hospitals" : "clinics"} in Google Maps` : "Search Google Maps instead"} <ArrowRight size={15} />
      </a>
      <p className="small-muted">
        {provider === "osm" && "© OpenStreetMap contributors. "}Confirm services, hours and availability with the facility.
      </p>
      <p className="small-muted"><a href="/privacy.html" target="_blank" rel="noopener noreferrer">Privacy</a> · <a href="/terms.html" target="_blank" rel="noopener noreferrer">Terms</a></p>
    </section>
  );
}
