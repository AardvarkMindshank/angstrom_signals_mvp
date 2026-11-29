import React, { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { T, lang } from "../lib/i18n.js";

// 🎙️ Speak instead of typing (29 Nov 2026): the browser's own speech recognition (Chrome, Edge, Safari; free, nothing
// sent to our servers). Words appear in the box as you speak; it stops by itself when you pause (or press stop), and
// the box is ready to send. Shown only where the
// browser can do it. <Mic value={text} onChange={setText} max={160} /> (max: the box's own length limit)
const Recognition = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);
export const canSpeak = !!Recognition;

// The app's language as a speech language: the device's own variety when it matches (en-GB, pt-BR), else the code.
export function speechLang(code = lang, device = typeof navigator !== "undefined" ? navigator.language : "") {
  const base = String(code || "en").split("-")[0].toLowerCase();
  if (device && device.toLowerCase().split("-")[0] === base) return device;
  return { en: "en-US", "pt-BR": "pt-BR", "zh-CN": "zh-CN", pt: "pt-BR", zh: "zh-CN" }[code] || code || "en-US";
}

// What was there before speaking, then what is being said, with one space between.
export function joinSpoken(before, said) {
  const a = String(before || ""), b = String(said || "").trim();
  if (!b) return a;
  return a && !/\s$/.test(a) ? `${a} ${b}` : a + b;
}

export default function Mic({ value, onChange, disabled, max, onDone, size = 18, big }) {   // big: the Journal check-in's round gold button
  const [on, setOn] = useState(false);
  const [msg, setMsg] = useState("");
  const [live, setLive] = useState(false);   // the microphone is on (the browser's permission question answered)
  const rec = useRef(null);
  const before = useRef("");
  const quiet = useRef(null);
  useEffect(() => () => { clearTimeout(quiet.current); try { rec.current && rec.current.abort(); } catch (e) { /* gone */ } }, []);
  if (!Recognition) return null;

  const stop = () => { try { rec.current && rec.current.stop(); } catch (e) { /* already stopped */ } };
  const start = () => {
    setMsg("");
    const r = new Recognition();
    r.lang = speechLang();
    r.interimResults = true;
    r.continuous = false;          // one go: it ends by itself after a pause (more reliable on phones)
    before.current = value || "";
    let heard = false;
    clearTimeout(quiet.current);
    setLive(false);
    r.onaudiostart = () => {        // only once the microphone is on: the 8 silent seconds don't count the permission question
      setLive(true);
      quiet.current = setTimeout(() => { if (!heard) { setMsg(T("Didn't catch anything. Press the microphone and try again.")); try { r.abort(); } catch (e) { /* gone */ } } }, 8000);
    };
    r.onresult = (ev) => {          // everything said in this go, rebuilt each time (no piece counted twice)
      heard = true;
      let said = "";
      for (let i = 0; i < ev.results.length; i++) said = joinSpoken(said, ev.results[i][0].transcript);
      const text = joinSpoken(before.current, said);
      onChange(max ? text.slice(0, max) : text);
    };
    r.onerror = (ev) => {
      if (ev.error === "not-allowed" || ev.error === "service-not-allowed") setMsg(T("The microphone is blocked. Allow it for this site in your browser's settings."));
      else if (ev.error === "no-speech") setMsg(T("Didn't catch anything. Press the microphone and try again."));
      else if (ev.error !== "aborted") setMsg(T("Voice input isn't working just now. Please type instead."));
    };
    r.onend = () => { clearTimeout(quiet.current); setOn(false); setLive(false); if (heard && onDone) onDone(); };
    rec.current = r;
    try { r.start(); setOn(true); } catch (e) { setOn(false); }
  };

  return (
    <span className={"micwrap" + (big ? " big" : "")}>
      <button type="button" className={"ghost icon mic" + (on ? " on" : "") + (big ? " big" : "")} disabled={disabled} onClick={on ? stop : start}
        aria-pressed={on} aria-label={on ? T("Stop listening") : T("Speak instead of typing")} title={on ? T("Stop listening") : T("Speak instead of typing")}>
        <Icon n={on ? "square" : "mic"} size={size} tone={false} />
      </button>
      {on && <span className="micmsg live" role="status">{live ? T("Listening… pause or press stop when you're done") : T("Allow the microphone when your browser asks.")}</span>}
      {!on && msg && <span className="micmsg" role="alert">{msg}</span>}
    </span>
  );
}
