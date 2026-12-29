/* Solaris LAB-02 Optional Browser Voice Controller (v1.2.1 — Zero External Network Calls) */
(function () {
  "use strict";

  function normalizePolish(text) {
    return String(text || "")
      .toLowerCase()
      .replace(/ą/g, "a")
      .replace(/ć/g, "c")
      .replace(/ę/g, "e")
      .replace(/ł/g, "l")
      .replace(/ń/g, "n")
      .replace(/ó/g, "o")
      .replace(/ś/g, "s")
      .replace(/[źż]/g, "z")
      .trim();
  }

  function handleVoiceCommand(rawText) {
    const cmd = normalizePolish(rawText);
    const api = window.SolarisLab02;
    if (!api) return false;
    if (cmd.includes("spotkanie")) {
      api.switchMode("meeting");
      return true;
    }
    if (cmd.includes("pelny")) {
      api.switchMode("full");
      return true;
    }
    if (cmd.includes("sprzecznosc")) {
      api.switchLayer("contradictions");
      return true;
    }
    if (cmd.includes("wszystk")) {
      api.switchLayer("all");
      return true;
    }
    return false;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("btnVoiceToggle");
    if (!btn) return;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      btn.setAttribute("title", "Rozpoznawanie mowy niedostępne w tej przeglądarce.");
      btn.addEventListener("click", () => {
        const banner = document.getElementById("activeFocusBanner");
        if (banner) banner.textContent = "Obsługa poleceń głosowych wymaga przeglądarki wspierającej Web Speech API.";
      });
      return;
    }
    let active = false;
    let rec = null;
    btn.addEventListener("click", () => {
      if (active && rec) {
        rec.stop();
        active = false;
        btn.classList.remove("active");
        return;
      }
      rec = new SR();
      rec.lang = "pl-PL";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = (ev) => {
        const transcript = ev.results && ev.results[0] && ev.results[0][0] ? ev.results[0][0].transcript : "";
        handleVoiceCommand(transcript);
      };
      rec.onend = () => {
        active = false;
        btn.classList.remove("active");
      };
      active = true;
      btn.classList.add("active");
      rec.start();
    });
  });
})();
