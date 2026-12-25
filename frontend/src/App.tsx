import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Check,
  ChevronRight,
  CircleHelp,
  FileText,
  Heart,
  ImagePlus,
  Languages,
  LoaderCircle,
  MapPin,
  Menu,
  MessageCircle,
  Navigation,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  Volume2,
  X,
} from "lucide-react";
import { useRegisterSW } from "virtual:pwa-register/react";
import { API, request, type Answer, type Row, type Source } from "./api";
import CareFinder from "./CareFinder";
import AnswerBody from "./AnswerBody";
import AccountPanel, {type AccountUser} from './AccountPanel';

type Page = "home" | "chat" | "report" | "skin" | "care";
type ChatItem = {
  role: "user" | "assistant";
  content: string;
  result?: Answer;
  language: "en" | "hi";
};
type Health = {
  topics: number;
  chat_ai: boolean;
  vision_ai: boolean;
  knowledge: { fetched_at: string };
  private_reference?: {
    enabled: boolean;
    title: string | null;
    passages: number;
  };
};
const pages = [
  { id: "home", label: "Overview", icon: Heart },
  { id: "chat", label: "Ask Medibot", icon: MessageCircle },
  { id: "report", label: "Report Explanation", icon: FileText },
  { id: "skin", label: "Photo Analysis", icon: ImagePlus },
  { id: "care", label: "Find Care", icon: MapPin },
] as const;
const AI_PERMISSION_KEY = "medibot-ai-permission-v1";
function rememberedAIPermission() {
  try { return localStorage.getItem(AI_PERMISSION_KEY) === "granted"; } catch { return false; }
}
const emptyRow = (): Row => ({ name: "", value: "", unit: "", reference: "" });
const sampleRows: Row[] = [
  { name: "Hemoglobin", value: "10.2", unit: "g/dL", reference: "12.0 - 15.5" },
  { name: "Platelets", value: "250", unit: "10^9/L", reference: "150 - 400" },
];
const rangeLabel = (status: string | undefined, language: "en" | "hi") =>
  (language === "hi"
    ? {
        high: "सीमा से अधिक",
        low: "सीमा से कम",
        within: "दी गई सीमा में",
        unclear: "अस्पष्ट",
      }
    : {
        high: "Above printed range",
        low: "Below printed range",
        within: "Within printed range",
        unclear: "Needs clarification",
      })[status as "high" | "low" | "within" | "unclear"] ||
  "Needs clarification";

export default function App() {
  const [page, setPage] = useState<Page>("chat"),
    [language, setLanguage] = useState<"en" | "hi">("en");
  const [health, setHealth] = useState<Health | null>(null),
    [status, setStatus] = useState("Connecting to the knowledge service…");
  const [consent, setConsent] = useState(rememberedAIPermission),
    [showPrivacy, setShowPrivacy] = useState(false),
    [source, setSource] = useState<Source | null>(null);
  const [menu, setMenu] = useState(false),
    [install, setInstall] = useState<any>(null),
    [audioNotice, setAudioNotice] = useState("");
  const [chat, setChat] = useState<ChatItem[]>([]),
    [question, setQuestion] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [account,setAccount]=useState<AccountUser|null>(null);
  const [authReady,setAuthReady]=useState(false);
  const [conversationId,setConversationId]=useState<string|null>(null);
  const [historyRevision,setHistoryRevision]=useState(0);
  useEffect(()=>{
    setChat([]);setConversationId(null);setFile(null);setRows([]);setReportResult(null);setReportOverview(null);setSkinResult(null);setSymptoms('');
  },[account?.id]);
  const [reportOverview, setReportOverview] = useState<Answer | null>(null);
  const [file, setFile] = useState<File | null>(null),
    [preview, setPreview] = useState(""),
    [rows, setRows] = useState<Row[]>([]),
    [confirmed, setConfirmed] = useState(false),
    [reportResult, setReportResult] = useState<Row[] | null>(null),
    [notice, setNotice] = useState(""),
    [fixture, setFixture] = useState(false);
  const [reportLanguage, setReportLanguage] = useState<"en" | "hi">("en"),
    [skinLanguage, setSkinLanguage] = useState<"en" | "hi">("en");
  const [symptoms, setSymptoms] = useState(""),
    [skinResult, setSkinResult] = useState<Answer | null>(null);
  const [location, setLocation] = useState(""),
    [careType, setCareType] = useState("hospital"),
    [geoBusy, setGeoBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null),
    bottom = useRef<HTMLDivElement>(null),
    heading = useRef<HTMLHeadingElement>(null);
  const {
    needRefresh: [needRefresh],
    updateServiceWorker,
  } = useRegisterSW();
  useEffect(() => {
    let active = true;
    const slow = setTimeout(
      () =>
        active &&
        setStatus(
          "Waking up the free server. The first connection can take about a minute.",
        ),
      6000,
    );
    request<Health>("/health")
      .then((h) => {
        clearTimeout(slow);
        if (active) {
          setHealth(h);
          setStatus("Knowledge service connected");
        }
      })
      .catch(() => {
        clearTimeout(slow);
        if (active)
          setStatus(
            "Service unavailable. You can still explore; retry by refreshing.",
          );
      });
    return () => {
      active = false;
      clearTimeout(slow);
    };
  }, []);
  useEffect(() => {
    const fn = (e: Event) => {
      e.preventDefault();
      setInstall(e);
    };
    window.addEventListener("beforeinstallprompt", fn);
    return () => window.removeEventListener("beforeinstallprompt", fn);
  }, []);
  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [chat, busy]);
  useEffect(() => {
    if (source || showPrivacy) dialog.current?.showModal();
    else dialog.current?.close();
  }, [source, showPrivacy]);
  const go = (p: Page) => {
    window.speechSynthesis?.cancel();
    setPage(p);
    setMenu(false);
    setError("");
    setFile(null);
    setSkinResult(null);
    setAudioNotice("");
    setTimeout(() => heading.current?.focus(), 0);
  };
  const listen = (text: string, lang = language) => {
    if (!("speechSynthesis" in window)) {
      setAudioNotice("This device does not support spoken answers.");
      return;
    }
    speechSynthesis.cancel();
    const voices = speechSynthesis.getVoices();
    const voice = voices.find((v) => v.lang.startsWith(lang));
    if (!voice && lang === "hi") {
      setAudioNotice(
        "A Hindi voice is not installed on this device. Please add Hindi in your device’s text-to-speech settings.",
      );
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
    if (voice) utterance.voice = voice;
    utterance.rate = 0.92;
    speechSynthesis.speak(utterance);
    setAudioNotice("Reading the displayed answer. Use Stop audio to stop.");
  };
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  };
  const requireAI = () => {
    if (consent) return true;
    setConsent(true);
    try { localStorage.setItem(AI_PERMISSION_KEY, "granted"); } catch { /* Session permission still works. */ }
    return true;
  };
  const ask = (text = question) => {
    if (!text.trim() || busy || !authReady || !requireAI()) return;
    setPage("chat");
    const history = chat
      .slice(-8)
      .map(({ role, content }) => ({ role, content: content.slice(0, 2500) }));
    setChat((c) => [...c, { role: "user", content: text, language }]);
    setQuestion("");
    run(async () => {
      const result = await request<Answer>("/chat", {
        question: text,
        language,
        consent: true,
        book_consent: true,
        history,
        detail: "detailed",
        conversation_id: conversationId,
      });
      if(result.conversation_id){setConversationId(result.conversation_id);setHistoryRevision(r=>r+1);}
      setChat((c) => [
        ...c,
        { role: "assistant", content: result.answer, result, language },
      ]);
    });
  };
  const chooseFile = (f: File | undefined) => {
    setError("");
    setReportResult(null);
    setReportOverview(null);
    setSkinResult(null);
    setNotice("");
    setRows([]);
    setFixture(false);
    setConfirmed(false);
    if (!f) return;
    if (f.size > 6 * 1024 * 1024) {
      setError("Choose a file smaller than 6 MB.");
      return;
    }
    if (
      ![
        "image/jpeg",
        "image/png",
        "image/webp",
        ...(page === "report" ? ["application/pdf"] : []),
      ].includes(f.type)
    ) {
      setError("Use a JPEG, PNG, WebP image or PDF report.");
      return;
    }
    setFile(f);
  };
  const extract = () =>
    run(async () => {
      if (!file) return;
      const data = new FormData();
      data.append("file", file);
      if (file.type !== "application/pdf" && !requireAI()) return;
      data.append("consent", String(consent || file.type !== "application/pdf"));
      const result = await request<{
        rows: Row[];
        notice: string;
        method: string;
      }>("/reports/extract", data);
      setRows(result.rows.length ? result.rows : [emptyRow()]);
      setNotice(result.method + ". " + result.notice);
      setConfirmed(false);
    });
  const explain = () =>
    run(async () => {
      if (!requireAI()) return;
      const result = await request<{
        rows: Row[];
        notice: string;
        overview?: Answer;
      }>("/reports/explain", { rows, confirmed, language, consent: true, book_consent: true });
      setReportResult(result.rows);
      setReportOverview(result.overview || null);
      setReportLanguage(language);
      setNotice(result.notice);
    });
  const analyzeSkin = () =>
    run(async () => {
      if (!file) return;
      const data = new FormData();
      data.append("file", file);
      data.append("symptoms", symptoms);
      data.append("language", language);
      if (!requireAI()) return;
      data.append("consent", "true");
      data.append("book_consent", "true");
      setSkinResult(await request<Answer>("/skin", data));
      setSkinLanguage(language);
    });
  const getLocation = () => {
    setGeoBusy(true);
    setError("");
    if (!navigator.geolocation) {
      setError("Location is not available. Enter your area instead.");
      setGeoBusy(false);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setLocation(
          `${p.coords.latitude.toFixed(5)},${p.coords.longitude.toFixed(5)}`,
        );
        setGeoBusy(false);
      },
      () => {
        setError("Location was not shared. You can enter your city or area.");
        setGeoBusy(false);
      },
      { timeout: 15000, maximumAge: 60000 },
    );
  };
  const sourceLinks = (sources: Source[]) => (
    <div className="source-links">
      {sources.map((s) => (
        <button className="source-chip" key={s.id} onClick={() => setSource(s)}>
          <BookOpen size={14} />
          {s.title}
          <ChevronRight size={13} />
        </button>
      ))}
    </div>
  );
  const answerCard = (a: Answer, lang = language) => (
    <div className="answer-content">
      <span className="eyebrow">{a.mode}</span>
      <AnswerBody text={a.answer} language={lang} />
      {sourceLinks(a.sources)}
      {a.notice && <p className="answer-notice">{a.notice}</p>}
      {a.history_notice && <p className="answer-notice">{a.history_notice}</p>}
      <div className="answer-actions">
        <button
          className="text-button"
          onClick={(event) => {
            const displayed = event.currentTarget
              .closest(".answer-content")
              ?.querySelector<HTMLElement>(".answer-text");
            listen(displayed?.innerText || a.answer, lang);
          }}
        >
          <Volume2 size={16} /> Listen to this answer
        </button>

      </div>
    </div>
  );
  const uploader = (skin = false) => (
    <div className="upload-area">
      <input
        id="upload"
        type="file"
        accept={
          skin
            ? "image/jpeg,image/png,image/webp"
            : "application/pdf,image/jpeg,image/png,image/webp"
        }
        onChange={(e) => chooseFile(e.target.files?.[0])}
      />
      <label htmlFor="upload">
        <span className="upload-symbol">
          <Upload size={26} />
        </span>
        <strong>
          {file
            ? file.name
            : skin
              ? "Choose a photo"
              : "Choose your blood report"}
        </strong>
        <span>
          {skin ? "JPEG, PNG or WebP" : "PDF, JPEG, PNG or WebP"} · up to 6 MB
        </span>
        <span className="button secondary">
          {file ? "Change file" : "Browse files"}
          <ArrowRight size={16} />
        </span>
      </label>
      {file && (
        <div className="preview">
          {file.type.startsWith("image/") ? (
            <img src={preview} alt="Your selected upload preview" />
          ) : (
            <div className="pdf-preview">
              <FileText />
              PDF selected · check it alongside the extracted values
            </div>
          )}
          <button className="text-button" onClick={() => setFile(null)}>
            <X size={15} /> Remove file
          </button>
        </div>
      )}
    </div>
  );
  const consentBox = <div className="ai-inline-privacy">
    {!consent && <p className="small-muted" id="ai-sharing-note">Sending with AI shares your question/recent chat, photo or reviewed report values and relevant MedlinePlus/book excerpts with Groq.</p>}
    <button className="text-button ai-settings-link" onClick={() => setShowPrivacy(true)}>Privacy & AI settings</button>
  </div>;
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className={`sidebar ${menu ? "open" : ""}`}>
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            go("chat");
          }}
        >
          <span className="brand-mark">
            <Activity size={27} />
          </span>
          <span>
            medibot<span className="version">V3</span>
            <small>A little clarity. A little care.</small>
          </span>
        </a>
        <span className="nav-label">YOUR HEALTH, MADE CLEARER</span>
        <nav aria-label="Main navigation">
          {pages.map((p) => (
            <button
              key={p.id}
              onClick={() => go(p.id)}
              className={page === p.id ? "active" : ""}
              aria-current={page === p.id ? "page" : undefined}
            >
              <p.icon size={19} />
              <span>{p.label}</span>
              {page === p.id && <span className="nav-dot" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="gentle-note">
            <span className="little-heart">
              <Heart size={19} />
            </span>
            <strong>Here to help you understand.</strong>
            <p>
              Good questions are the first step toward better conversations with
              your doctor.
            </p>
          </div>
          <button className="privacy-link" onClick={() => setShowPrivacy(true)}>
            <ShieldCheck size={17} /> Privacy & how Medibot works
          </button>
          <div className="sidebar-footer">
            <span className="status-dot" /> Educational AI · Not a doctor
          </div>
        </div>
      </aside>
      {menu && (
        <button
          className="mobile-scrim"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <div className="main-shell">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-menu"
              onClick={() => setMenu(!menu)}
              aria-label="Open navigation"
            >
              <Menu />
            </button>
            <span className="header-crumb">Your space for health clarity</span>
          </div>
          <div className="top-actions">
            <AccountPanel onUser={setAccount} onReady={setAuthReady} revision={historyRevision}
              onOpen={(id,messages)=>{setPage('chat');setConversationId(id);setChat(messages);setError('');}}
              onDeleted={(id)=>{if(!id||id===conversationId){setChat([]);setConversationId(null);}setHistoryRevision(r=>r+1);}}/>
            <span className="ai-badge">
              <Sparkles size={13} /> AI health assistant
            </span>
            <label className="language-switch">
              <Languages size={16} />
              <span className="sr-only">Answer language</span>
              <select
                aria-label="Answer language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as "en" | "hi")}
              >
                <option value="en">English</option>
                <option value="hi">हिंदी</option>
              </select>
            </label>
            {install && (
              <button
                className="install-button"
                onClick={async () => {
                  await install.prompt();
                  setInstall(null);
                }}
              >
                <ArrowDownToLine size={16} />
                <span>Install</span>
              </button>
            )}
          </div>
        </header>
        <nav className="primary-tabs" aria-label="Main tabs">
          {pages.slice(1).map((p) => (
            <button
              key={p.id}
              aria-current={page === p.id ? "page" : undefined}
              className={page === p.id ? "active" : ""}
              onClick={() => go(p.id)}
            >
              <p.icon size={19} />
              {p.label}
            </button>
          ))}
        </nav>
        <main id="main" tabIndex={-1}>
          {page === "home" ? (
            <>
              <section className="hero">
                <div className="hero-copy">
                  <div className="section-kicker">
                    <span /> A CALMER PLACE TO START
                  </div>
                  <h1 ref={heading} tabIndex={-1}>
                    Health questions?
                    <br />
                    <span>Let’s make them clearer.</span>
                  </h1>
                  <p>
                    Understand the medical words, the numbers, and the next
                    steps — in a language that feels like yours.
                  </p>
                  <button className="button primary" onClick={() => go("chat")}>
                    <MessageCircle size={18} /> Let’s talk about it{" "}
                    <ArrowRight size={17} />
                  </button>
                  <span className="hero-footnote">
                    <ShieldCheck size={14} /> Information you can trace. Space
                    to ask.
                  </span>
                </div>
                <div className="hero-art" aria-hidden="true">
                  <div className="orbit orbit-one" />
                  <div className="orbit orbit-two" />
                  <div className="art-spark spark-one">+</div>
                  <div className="art-spark spark-two">+</div>
                  <div className="art-leaf leaf-one" />
                  <div className="art-leaf leaf-two" />
                  <div className="art-leaf leaf-three" />
                  <div className="art-core">
                    <Heart size={77} strokeWidth={1.2} />
                    <Activity className="heart-pulse" size={50} />
                  </div>
                  <div className="floating-label">
                    <span>
                      <Check size={15} />
                    </span>{" "}
                    A little understanding goes a long way.
                  </div>
                </div>
              </section>
              <section className="tools-section">
                <div className="section-heading">
                  <div>
                    <span className="section-kicker">ONE STEP AT A TIME</span>
                    <h2>How can we help today?</h2>
                  </div>
                  <span className="small-muted">Start wherever you are.</span>
                </div>
                <div className="tool-grid">
                  {[
                    {
                      id: "chat",
                      icon: MessageCircle,
                      color: "teal",
                      tag: "LET’S TALK",
                      title: "Ask Medibot",
                      text: "A health question, a confusing term, or just something on your mind.",
                      action: "Start a conversation",
                    },
                    {
                      id: "report",
                      icon: FileText,
                      color: "blue",
                      tag: "MAKE SENSE OF THE NUMBERS",
                      title: "Understand a Report",
                      text: "Review your blood test values and understand what they measure.",
                      action: "Explore your report",
                    },
                    {
                      id: "skin",
                      icon: ImagePlus,
                      color: "peach",
                      tag: "A CLOSER LOOK",
                      title: "Check a Skin Photo",
                      text: "Share what you see and feel. Get cautious guidance, never a diagnosis.",
                      action: "Share a photo",
                    },
                    {
                      id: "care",
                      icon: MapPin,
                      color: "lavender",
                      tag: "TAKE THE NEXT STEP",
                      title: "Find Care",
                      text: "Find a nearby clinic or hospital when you need a human to help.",
                      action: "Look for nearby care",
                    },
                  ].map((t) => (
                    <button
                      key={t.id}
                      className={`tool-card ${t.color}`}
                      onClick={() => go(t.id as Page)}
                    >
                      <span className="tool-icon">
                        <t.icon size={25} />
                      </span>
                      <span className="card-kicker">{t.tag}</span>
                      <h3>{t.title}</h3>
                      <p>{t.text}</p>
                      <span className="card-action">
                        {t.action}
                        <ArrowRight size={17} />
                      </span>
                    </button>
                  ))}
                </div>
              </section>
              <section className="trust-strip">
                <div>
                  <BookOpen size={22} />
                  <span>
                    <strong>Knowledge with a source</strong>
                    <small>Based on MedlinePlus health-topic summaries.</small>
                  </span>
                </div>
                <div>
                  <Languages size={23} />
                  <span>
                    <strong>Your language. Your pace.</strong>
                    <small>English or हिंदी, with spoken answers.</small>
                  </span>
                </div>
                <div>
                  <ShieldCheck size={23} />
                  <span>
                    <strong>You’re in control</strong>
                    <small>External AI only with your permission.</small>
                  </span>
                </div>
              </section>
              <section className="start-small">
                <div>
                  <span className="section-kicker">
                    NOT SURE WHERE TO BEGIN?
                  </span>
                  <h2>A small question is a good start.</h2>
                </div>
                <div className="suggestions">
                  {[
                    "What is anemia?",
                    "What does blood pressure mean?",
                    "How does sleep affect health?",
                  ].map((q) => (
                    <button key={q} onClick={() => ask(q)}>
                      {q}
                      <ArrowRight size={14} />
                    </button>
                  ))}
                </div>
              </section>
            </>
          ) : (
            <>
              <div className="page-heading">
                <div className="section-kicker">
                  {page === "chat"
                    ? "A CONVERSATION, AT YOUR PACE"
                    : page === "report"
                      ? "FROM NUMBERS TO UNDERSTANDING"
                      : page === "skin"
                        ? "LET’S LOOK WITH CARE"
                        : "THE NEXT STEP IS HUMAN"}
                </div>
                <h1 ref={heading} tabIndex={-1}>
                  {pages.find((p) => p.id === page)?.label}
                </h1>
                <p>
                  {page === "chat"
                    ? "Ask a question in your own words. We’ll help you find a little clarity."
                    : page === "report"
                      ? "Your report, with you in control. Check every value before we explain it."
                      : page === "skin"
                        ? "A photo can add context. It cannot confirm a diagnosis."
                        : "Find a place to ask your questions in person."}
                </p>
              </div>
              {page === "chat" && (
                <div className="workspace chat-workspace">
                  <div className="workspace-toolbar">
                    <span>
                      <span className="status-dot" />
                      {health?.chat_ai
                        ? "AI explanations"
                        : "AI service unavailable · source reading"}
                    </span>
                    <button
                      className="text-button"
                      onClick={() => {
                        setChat([]);
                        setConversationId(null);
                        window.speechSynthesis?.cancel();
                      }}
                    >
                      <Plus size={16} /> New conversation
                    </button>
                  </div>
                  <div className="chat-log" aria-live="polite">
                    {!chat.length ? (
                      <div className="chat-empty">
                        <span className="empty-icon">
                          <MessageCircle size={29} />
                        </span>
                        <h2>What would you like to understand?</h2>
                        <p>
                          You don’t need the right medical words.
                          <br />A simple question is enough to begin.
                        </p>
                        <div className="suggestions">
                          {[
                            "What is anemia?",
                            "What is diabetes?",
                            "Why do we get a fever?",
                          ].map((q) => (
                            <button onClick={() => ask(q)} key={q}>
                              {q}
                              <ArrowRight size={14} />
                            </button>
                          ))}
                        </div>
                      </div>
                    ) : (
                      chat.map((m, i) => (
                        <div className={`message ${m.role}`} key={i}>
                          {m.role === "assistant" && (
                            <span className="message-avatar">
                              <Activity size={18} />
                            </span>
                          )}
                          <div>
                            {m.result ? (
                              answerCard(m.result, m.language)
                            ) : (
                              <p lang={m.language}>{m.content}</p>
                            )}
                          </div>
                        </div>
                      ))
                    )}
                    {busy && (
                      <div className="loading" role="status">
                        <LoaderCircle className="spin" size={19} /> Finding a
                        little clarity… The free server may need a minute to
                        wake up.
                      </div>
                    )}
                    <div ref={bottom} />
                  </div>
                  <div className="composer-area">
                    <form
                      className="composer"
                      onSubmit={(e) => {
                        e.preventDefault();
                        ask();
                      }}
                    >
                      <textarea
                        aria-label="Your health question"
                        maxLength={2000}
                        rows={2}
                        placeholder={
                          language === "hi"
                            ? "अपना सवाल पूछें या लक्षण बताएँ…"
                            : "Ask a health question or describe your symptoms…"
                        }
                        value={question}
                        onChange={(e) => setQuestion(e.target.value)}
                        onKeyDown={(e) => {
                          if (
                            e.key === "Enter" &&
                            !e.shiftKey &&
                            !e.nativeEvent.isComposing
                          ) {
                            e.preventDefault();
                            ask();
                          }
                        }}
                      />
                      <button
                        className="send-button"
                        disabled={busy || !authReady || !question.trim()}
                        aria-label="Send question with AI"
                        title="Send with AI"
                        aria-describedby={!consent ? "ai-sharing-note" : undefined}
                      >
                        <ArrowUp size={22} />
                      </button>
                    </form>
                    {consentBox}
                    <p className="composer-note">
                      {health?.chat_ai
                        ? "AI can make mistakes. Check sources and important decisions with a clinician."
                        : "No API key? You can still read approved English source excerpts. Full Hindi answers need live AI."}
                    </p>
                  </div>
                </div>
              )}
              {page === "report" && (
                <div className="flow-grid">
                  <section className="workspace flow-main">
                    <div className="step-label">
                      <span>1</span> Upload or enter your values
                    </div>
                    {uploader()}
                    <div className="upload-actions">
                      <button
                        className="button primary"
                        disabled={!file || busy}
                        onClick={extract}
                      >
                        <FileText size={17} /> Extract printed values
                      </button>
                      <button
                        className="text-button"
                        onClick={() => {
                          setRows([emptyRow()]);
                          setReportResult(null);
                          setReportOverview(null);
                          setNotice(
                            "Manual entry · use only the values and ranges printed on your own report.",
                          );
                          setFixture(false);
                          setConfirmed(false);
                        }}
                      >
                        Enter manually
                      </button>
                    </div>
                    <button
                      className="fixture-button"
                      onClick={() => {
                        setRows(sampleRows.map((r) => ({ ...r })));
                        setFixture(true);
                        setNotice(
                          "DEVELOPMENT FIXTURE · synthetic values, not a patient report.",
                        );
                        setConfirmed(false);
                        setReportResult(null);
                        setReportOverview(null);
                      }}
                    >
                      Try a labelled sample report <ChevronRight size={15} />
                    </button>
                    {consentBox}
                    {rows.length > 0 && (
                      <section className="review-section">
                        <div className="step-label">
                          <span>2</span> Review & correct every field
                        </div>
                        {fixture && (
                          <div className="fixture-banner">
                            SYNTHETIC DEVELOPMENT FIXTURE — NOT YOUR RESULTS
                          </div>
                        )}
                        <p className="small-muted">
                          Use the printed range appropriate to you. Leave
                          unreadable fields empty. Never substitute a general
                          “normal” range.
                        </p>
                        <div className="lab-rows">
                          {rows.map((row, i) => (
                            <div className="lab-row" key={i}>
                              {(
                                ["name", "value", "unit", "reference"] as const
                              ).map((key) => (
                                <label key={key}>
                                  {
                                    {
                                      name: "Test name",
                                      value: "Value",
                                      unit: "Unit",
                                      reference: "Printed range",
                                    }[key]
                                  }
                                  <input
                                    aria-label={`${key} ${i + 1}`}
                                    value={row[key]}
                                    onChange={(e) => {
                                      setRows((rs) =>
                                        rs.map((r, j) =>
                                          j === i
                                            ? { ...r, [key]: e.target.value }
                                            : r,
                                        ),
                                      );
                                      setConfirmed(false);
                                      setReportResult(null);
                                      setReportOverview(null);
                                    }}
                                    placeholder={
                                      {
                                        name: "e.g. Hemoglobin",
                                        value: "10.2",
                                        unit: "g/dL",
                                        reference: "12.0 - 15.5",
                                      }[key]
                                    }
                                    maxLength={
                                      key === "name"
                                        ? 100
                                        : key === "reference"
                                          ? 80
                                          : 40
                                    }
                                  />
                                </label>
                              ))}
                              <button
                                className="icon-button remove-row"
                                aria-label={`Remove test ${i + 1}`}
                                onClick={() => {
                                  setRows((rs) => rs.filter((_, j) => i !== j));
                                  setConfirmed(false);
                                  setReportResult(null);
                                  setReportOverview(null);
                                }}
                              >
                                <Trash2 size={17} />
                              </button>
                            </div>
                          ))}
                        </div>
                        <button
                          className="text-button"
                          disabled={rows.length >= 80}
                          onClick={() => {
                            setRows((rs) => [...rs, emptyRow()]);
                            setConfirmed(false);
                            setReportResult(null);
                            setReportOverview(null);
                          }}
                        >
                          <Plus size={16} /> Add a test
                        </button>
                        <label className="consent review-consent">
                          <input
                            type="checkbox"
                            checked={confirmed}
                            onChange={(e) => setConfirmed(e.target.checked)}
                          />
                          <span>
                            {fixture
                              ? "I have reviewed these synthetic example values."
                              : "I checked the test names, values, units, and the applicable printed ranges against my report."}
                          </span>
                        </label>
                        <button
                          className="button primary"
                          disabled={
                            !confirmed ||
                            busy ||
                            rows.some((r) => !r.name.trim())
                          }
                          onClick={explain}
                        >
                          Explain reviewed values with AI <ArrowRight size={17} />
                        </button>
                      </section>
                    )}
                    {notice && <p className="notice">{notice}</p>}
                    {reportOverview &&
                      answerCard(reportOverview, reportLanguage)}
                    {reportResult && (
                      <section className="report-results">
                        <div className="step-label">
                          <span>3</span> Understand your reviewed values
                        </div>
                        {reportResult.map((r, i) => (
                          <article
                            className={`result-card ${r.status}`}
                            key={i}
                          >
                            <div className="result-top">
                              <h3>{r.name}</h3>
                              <span className={`range-badge ${r.status}`}>
                                {rangeLabel(r.status, reportLanguage)}
                              </span>
                            </div>
                            <div className="result-value">
                              {r.value || "—"}{" "}
                              <small>{r.unit || "unit missing"}</small>
                            </div>
                            {r.difference_from_limit && <p className="small-muted">{r.difference_from_limit} {r.unit} {r.status==='high'?'above':'below'} the printed limit</p>}
                            <p className="small-muted">
                              Printed range: {r.reference || "Not provided"}
                            </p>
                            <p lang={reportLanguage}>{r.explanation}</p>
                            {sourceLinks(r.sources || [])}
                            <button
                              className="text-button"
                              onClick={() =>
                                listen(
                                  `${r.name}. ${rangeLabel(r.status, reportLanguage)}. ${r.value || "—"} ${r.unit || "unit missing"}. Printed range: ${r.reference || "Not provided"}. ${r.explanation}`,
                                  reportLanguage,
                                )
                              }
                            >
                              <Volume2 size={16} /> Listen
                            </button>
                          </article>
                        ))}
                      </section>
                    )}
                  </section>
                  <aside className="info-panel">
                    <span className="panel-icon">
                      <ShieldCheck size={24} />
                    </span>
                    <h3>Understanding, before conclusions.</h3>
                    <p>
                      We compare numbers with the ranges printed on your report
                      using code. We don’t guess missing units or ranges.
                    </p>
                    <ul>
                      <li>Cover your name and identifying details.</li>
                      <li>Digital PDFs can be read without external AI.</li>
                      <li>
                        Photos need a configured vision service and your
                        permission.
                      </li>
                      <li>An abnormal number doesn’t prove a disease.</li>
                    </ul>
                    <p className="small-muted">
                      No X-rays. No diagnosis. No stored reports.
                    </p>
                  </aside>
                </div>
              )}
              {page === "skin" && (
                <div className="flow-grid">
                  <section className="workspace flow-main">
                    {!health?.vision_ai && (
                      <div className="service-notice">
                        <CircleHelp size={21} />
                        <div>
                          <strong>
                            Photo analysis is currently unavailable
                          </strong>
                          <p>
                            A free vision model and backend API key must be
                            configured. You can preview a photo here, but no
                            analysis will be invented.
                          </p>
                        </div>
                      </div>
                    )}
                    {uploader(true)}
                    <label className="field-label" htmlFor="symptoms">
                      What have you noticed?
                    </label>
                    <textarea
                      id="symptoms"
                      rows={4}
                      value={symptoms}
                      maxLength={1500}
                      onChange={(e) => setSymptoms(e.target.value)}
                      placeholder="When did it start? Is it painful, itchy, or spreading? For a burn, what caused it?"
                    />
                    {consentBox}
                    <button
                      className="button primary"
                      disabled={
                        !file ||
                        !symptoms.trim() ||
                        busy ||
                        !health?.vision_ai
                      }
                      onClick={analyzeSkin}
                    >
                      <ImagePlus size={17} /> Request a cautious description with AI
                    </button>
                    {skinResult && answerCard(skinResult, skinLanguage)}
                    <div className="divider" />
                    <h3>General information, while you wait</h3>
                    <div className="suggestions">
                      <button onClick={() => ask("What are burns?")}>
                        Read about burns <ArrowRight size={14} />
                      </button>
                      <button onClick={() => ask("What are rashes?")}>
                        Read about rashes <ArrowRight size={14} />
                      </button>
                    </div>
                  </section>
                  <aside className="info-panel">
                    <span className="panel-icon">
                      <Heart size={24} />
                    </span>
                    <h3>Some things need a person.</h3>
                    <p>
                      If you are seriously unwell, have trouble breathing, or
                      are worried about a serious injury, seek urgent human
                      care. Do not wait for photo analysis.
                    </p>
                    <p>
                      Photos cannot show everything. Lighting and skin tone can
                      affect what an AI sees.
                    </p>
                    <button className="text-button" onClick={() => go("care")}>
                      Find human care <ArrowRight size={16} />
                    </button>
                  </aside>
                </div>
              )}
              {page === "care" && <CareFinder />}
            </>
          )}
          {error && (
            <div className="error" role="alert">
              <CircleHelp size={20} />
              <span>{error}</span>
              <button
                className="icon-button"
                aria-label="Dismiss error"
                onClick={() => setError("")}
              >
                <X size={17} />
              </button>
            </div>
          )}
          {busy && page !== "chat" && (
            <div className="loading" role="status">
              <LoaderCircle className="spin" size={20} /> Working on your
              request. A sleeping free server can take about a minute.
            </div>
          )}
          {audioNotice && (
            <div className="audio-notice" role="status">
              <Volume2 size={17} />
              {audioNotice}
              <button
                className="text-button"
                onClick={() => {
                  speechSynthesis.cancel();
                  setAudioNotice("");
                }}
              >
                Stop audio
              </button>
            </div>
          )}
          <footer className="page-footer">
            <div>
              <Activity size={15} />
              <span>
                AI assistant, not a doctor. For understanding, not diagnosis.
              </span>
            </div>
            <span title={status} className="connection">
              <span className={`status-dot ${health ? "" : "offline"}`} />
              {health
                ? `${health.topics.toLocaleString()} approved topics`
                : status}
            </span>
            <p>
              Source: MedlinePlus, National Library of Medicine. No affiliation
              or endorsement.
            </p>
          </footer>
        </main>
        <nav className="mobile-bottom" aria-label="Quick navigation">
          {pages.slice(1).map((p) => (
            <button
              key={p.id}
              className={page === p.id ? "active" : ""}
              onClick={() => go(p.id)}
              aria-current={page === p.id ? "page" : undefined}
            >
              <p.icon size={20} />
              <span>
                {
                  {
                    home: "Home",
                    chat: "Ask",
                    report: "Report",
                    skin: "Photo",
                    care: "Care",
                  }[p.id]
                }
              </span>
            </button>
          ))}
        </nav>
      </div>
      <dialog
        ref={dialog}
        className="details-dialog"
        aria-label={source ? source.title : "Privacy and how Medibot works"}
        onCancel={() => {
          setSource(null);
          setShowPrivacy(false);
        }}
        onClick={(e) => {
          if (e.target === dialog.current) {
            setSource(null);
            setShowPrivacy(false);
          }
        }}
      >
        <div className="dialog-heading">
          <span className="section-kicker">
            {source
              ? "KNOWLEDGE YOU CAN TRACE"
              : "YOUR INFORMATION, YOUR CHOICE"}
          </span>
          <button
            className="icon-button"
            aria-label="Close details"
            onClick={() => {
              setSource(null);
              setShowPrivacy(false);
            }}
          >
            <X />
          </button>
        </div>
        {source ? (
          <>
            <h2>{source.title}</h2>
            <p className="source-attribution">
              {source.source_type === "book"
                ? source.reference_title
                : "Source: MedlinePlus, National Library of Medicine."}
            </p>
            <dl>
              <dt>Retrieved</dt>
              <dd>{new Date(source.fetched_at).toLocaleDateString()}</dd>
              <dt>
                {source.source_type === "book" ? "Published" : "Topic created"}
              </dt>
              <dd>
                {source.source_type === "book"
                  ? source.published_year
                  : source.created || "Not supplied"}
              </dd>
              <dt>{source.source_type === "book" ? "Page" : "Dataset date"}</dt>
              <dd>
                {source.source_type === "book"
                  ? `PDF ${source.pdf_page}${source.printed_page ? ` · printed ${source.printed_page}` : ""}`
                  : source.dataset_date || "Not supplied"}
              </dd>
            </dl>
            <p className="small-muted">
              {source.source_type === "book"
                ? "Private local reference from 2002, not current clinical guidance. Prefer current MedlinePlus guidance where it differs. Extracted text may contain encoding/layout errors; check the original page. This copy is not cleared for public distribution."
                : "Retrieval date is not a medical review date. Original source is English; any Hindi AI explanation is a translation, not an official MedlinePlus translation."}
            </p>
            <div
              className="source-summary"
              lang="en"
              tabIndex={0}
              role="region"
              aria-label={
                source.source_type === "book"
                  ? "Retrieved book passage"
                  : "Original MedlinePlus summary"
              }
            >
              {source.summary}
            </div>
            <a
              className="button primary"
              href={
                source.source_type === "book" ? API + source.url : source.url
              }
              target="_blank"
              rel="noopener noreferrer"
            >
              {source.source_type === "book"
                ? "Open cited PDF page"
                : "Read original source"}{" "}
              <ArrowRight size={16} />
            </a>
          </>
        ) : (
          <>
            <h2>A clear view of your privacy.</h2>
            <p>
              Medibot is an educational AI assistant. It can make mistakes and
              does not diagnose or replace a clinician.
            </p>
            <h3>What stays in your session</h3>
            <p>
              Recent messages and upload previews live in this tab’s memory, not
              local storage. Refresh or clear the conversation to remove them. Only the AI permission preference is saved across refreshes.
              The backend does not save reports or conversations.
            </p>
            <h3>When another service is involved</h3>
            <p>
              When you submit using an AI action, questions and up to eight recent
              messages, or a selected photo and symptoms, are sent through our
              backend to Groq. Groq’s own data policy applies. This permission
              does not send the PDF itself: digital PDFs are parsed on our
              backend without AI. Optional report explanations send the reviewed values.
            </p>
            {health?.private_reference?.enabled && (
              <p>
                The named local Gale reference is connected. With your AI permission, short relevant book
                passages may also be sent to Groq alongside your question. The
                private PDF/index are excluded from Git and public deployment;
                the full book is never sent as one upload.
              </p>
            )}
            <a
              href="https://console.groq.com/docs/your-data"
              target="_blank"
              rel="noopener noreferrer"
            >
              Read Groq’s data policy
            </a>
            <p>
              Remove names, IDs and faces before uploading. Uploads are limited
              to 6 MB, processed in memory, and closed after processing. Hosting
              providers may keep ordinary network access metadata.
            </p>
            <p>
              Device speech may use your device’s speech service. Find Care sends
              coordinates and a broad care category to the named map provider when
              you search. Opening directions shares the destination with Google Maps. No analytics or
              advertising trackers are included.
            </p>
            <h3>About the knowledge</h3>
            <p>
              Only approved MedlinePlus health-topic summaries are indexed.
              Linked third-party articles, drug monographs and images are
              excluded. These summaries do not answer every question.
            </p>
            <button
              className="button secondary"
              onClick={() => {
                setConsent(false);
                try { localStorage.removeItem(AI_PERMISSION_KEY); } catch { /* Session permission is still cleared. */ }
                setShowPrivacy(false);
              }}
            >
              Forget AI permission
            </button>
          </>
        )}
      </dialog>
      {needRefresh && (
        <div className="update-toast">
          An app update is ready. Refresh clears this session.
          <button onClick={() => updateServiceWorker(true)}>Update now</button>
        </div>
      )}
    </div>
  );
}
