import { Clover, Sparkles } from "lucide-react";
import { BotanicalSprig } from "./BotanicalSprig";

export default function AuthFrame({ children }) {
  return (
    <main className="auth-page">
      <section className="auth-story" aria-label="Welcome to Clover">
        <div className="auth-brand">
          <div className="brand-lockup">
            <span className="brand-mark"><Clover size={23} strokeWidth={2.2} /></span>
            <span className="brand-wordmark">Clover<small>everyday money, in balance</small></span>
          </div>
        </div>
        <div className="auth-story-copy">
          <span className="auth-story-kicker"><Sparkles size={15} /> A little more ease</span>
          <h1>Small choices. Steadier growth.</h1>
          <p>Make room for what matters, one thoughtful money moment at a time.</p>
        </div>
        <BotanicalSprig className="auth-story-art" />
        <p className="auth-story-footnote">A calmer way to see, shape, and tend to your finances.</p>
      </section>
      <section className="auth-content">{children}</section>
    </main>
  );
}
