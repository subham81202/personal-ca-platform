import { useEffect, useRef } from "react";
import { Icon } from "../../components/Icon";
import type { NavSection } from "../../components/AppShell";

function ReturnFile() {
  const frame = useRef<HTMLIFrameElement>(null);

  function playFile() {
    const tracks = frame.current?.contentDocument?.getAnimations() ?? [];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    for (const track of tracks) {
      if (reduced) track.finish();
      else track.play();
    }
  }

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    function updatePreference() {
      if (preference.matches) playFile();
    }
    preference.addEventListener("change", updatePreference);
    return () => preference.removeEventListener("change", updatePreference);
  }, []);

  return <iframe ref={frame} className="return-file" src={import.meta.env.BASE_URL + "motion/return-file/index.html"}
    title="Illustrated tax file" aria-hidden="true" tabIndex={-1} onLoad={playFile} />;
}

export function ReturnCover({ onNavigate }: { onNavigate: (section: NavSection) => void }) {
  return (
    <header className="return-cover">
      <div className="cover-copy">
        <span className="form-tag"><i/> ITR-1 preparation</span>
        <h1>Your return workspace</h1>
        <p>Keep your deadlines, supporting documents and return drafts together for the tax year.</p>
        <button className="cover-action" onClick={() => onNavigate("tax")}>Open tax calculator <Icon name="arrow"/></button>
      </div>
      <ReturnFile/>
    </header>
  );
}
