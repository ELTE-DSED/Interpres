"use client";

import Link from "next/link";
import Image from "next/image";

// Metadata is defined in app/layout.tsx (root) for this page

export default function LandingPage() {
  const handleScroll = (e: React.MouseEvent<HTMLAnchorElement, MouseEvent>) => {
    e.preventDefault();

    const href = e.currentTarget.href;
    const targetId = href.replace(/.*\#/, "");
    const elem = document.getElementById(targetId);
    if (elem) {
      // Find the scrollable container (DashboardLayout uses main)
      // Since it's the landing page, the main tag should be the scrollable element
      const scrollContainer = document.querySelector('main');
      if (scrollContainer) {
        scrollContainer.scrollTo({
          top: elem.offsetTop - 80, // offset for fixed header
          behavior: "smooth",
        });
      } else {
        // Fallback for window
        window.scrollTo({
          top: elem.offsetTop - 80,
          behavior: "smooth",
        });
      }
    }
  };

  return (
    <div className="min-h-screen bg-[#0d0a07] text-[#f5f0e6]">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 pointer-events-none">
        <div className="max-w-7xl mx-auto px-6 py-4 pointer-events-auto">
          <div
            className="flex items-center justify-between rounded-xl px-6 py-3 backdrop-blur-md"
            style={{
              background: 'rgba(26, 21, 16, 0.8)',
              border: '1px solid rgba(201, 162, 39, 0.2)',
            }}
          >
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg overflow-hidden shadow-lg">
                <Image
                  src="/images/logo.png"
                  alt="Interpres Logo"
                  width={40}
                  height={40}
                  className="w-full h-full object-cover"
                />
              </div>
              <span className="text-xl text-[#c9a227]" style={{ fontFamily: "'Cinzel', serif" }}>
                Interpres
              </span>
            </div>

            <div className="flex items-center gap-6">
              <a href="#features" onClick={handleScroll} className="text-[#d4c5a9] hover:text-[#c9a227] transition-colors" style={{ fontFamily: "'Cinzel', serif" }}>
                Features
              </a>
              <a href="#how-it-works" onClick={handleScroll} className="text-[#d4c5a9] hover:text-[#c9a227] transition-colors" style={{ fontFamily: "'Cinzel', serif" }}>
                How It Works
              </a>
              <Link
                href="/scriptorium"
                className="px-5 py-2 rounded-lg bg-gradient-to-r from-[#c9a227] to-[#8b7355] text-[#1a1510] font-semibold hover:shadow-lg hover:shadow-[#c9a227]/20 transition-all"
                style={{ fontFamily: "'Cinzel', serif" }}
              >
                Launch App
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center justify-center overflow-hidden">
        {/* Background effects */}
        <div className="absolute inset-0">
          <div
            className="absolute inset-0"
            style={{
              background: 'radial-gradient(circle at 30% 30%, rgba(201, 162, 39, 0.15) 0%, transparent 50%)',
            }}
          />
          <div
            className="absolute inset-0"
            style={{
              background: 'radial-gradient(circle at 70% 70%, rgba(139, 115, 85, 0.1) 0%, transparent 50%)',
            }}
          />
        </div>

        {/* Decorative border lines */}
        <div className="absolute top-20 left-0 right-0 h-px bg-gradient-to-r from-transparent via-[#c9a227]/30 to-transparent" />
        <div className="absolute bottom-20 left-0 right-0 h-px bg-gradient-to-r from-transparent via-[#c9a227]/30 to-transparent" />

        <div className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          <div
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full mb-8"
            style={{
              background: 'rgba(201, 162, 39, 0.1)',
              border: '1px solid rgba(201, 162, 39, 0.3)',
            }}
          >
            <span className="text-[#c9a227]">✦</span>
            <span className="text-sm text-[#c9a227]" style={{ fontFamily: "'Cinzel', serif", letterSpacing: '0.1em' }}>
              MEDIEVAL MANUSCRIPT ANALYSIS
            </span>
            <span className="text-[#c9a227]">✦</span>
          </div>

          <h1
            className="text-6xl md:text-7xl lg:text-8xl font-bold mb-6"
            style={{
              fontFamily: "'Cinzel', serif",
              color: '#c9a227',
              textShadow: '0 4px 30px rgba(201, 162, 39, 0.3)',
            }}
          >
            INTERPRES
          </h1>

          <p
            className="text-xl md:text-2xl text-[#d4c5a9] mb-4 italic"
            style={{ fontFamily: "'Cormorant Garamond', serif" }}
          >
            From Ancient Script to Modern Understanding
          </p>

          <p
            className="text-lg text-[var(--parchment-mid)] max-w-2xl mx-auto mb-12"
            style={{ fontFamily: "'Cormorant Garamond', serif" }}
          >
            AI-powered transcription and translation of medieval Latin manuscripts.
            Unlock centuries of knowledge with cutting-edge OCR and language models.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link
              href="/scriptorium"
              className="group px-8 py-4 rounded-xl bg-gradient-to-r from-[#c9a227] to-[#8b7355] text-[#1a1510] font-semibold text-lg hover:shadow-xl hover:shadow-[#c9a227]/30 transition-all flex items-center gap-2"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              Start Transcribing
              <svg className="w-5 h-5 group-hover:translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
              </svg>
            </Link>
            <a
              href="#how-it-works"
              onClick={handleScroll}
              className="px-8 py-4 rounded-xl text-[#c9a227] border border-[#c9a227]/40 hover:bg-[#c9a227]/10 transition-all"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              Learn More
            </a>
          </div>
        </div>

        {/* Scroll indicator */}
        <div className="absolute bottom-8 left-1/2 -translate-x-1/2 animate-bounce">
          <svg className="w-6 h-6 text-[#c9a227]/50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
          </svg>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-24 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-16">
            <h2
              className="text-4xl md:text-5xl text-[#c9a227] mb-4"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              Powerful Features
            </h2>
            <p className="text-[var(--parchment-mid)] text-lg" style={{ fontFamily: "'Cormorant Garamond', serif" }}>
              Everything you need to decipher medieval manuscripts
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                  </svg>
                ),
                title: "Advanced OCR",
                description: "State-of-the-art optical character recognition trained on historical scripts, including TrOCR and PaddleOCR models.",
              },
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                  </svg>
                ),
                title: "Latin Translation",
                description: "Powered by advanced language models including Gemini and local LLMs, with context-aware medieval Latin understanding.",
              },
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                  </svg>
                ),
                title: "Batch Processing",
                description: "Process multiple manuscript pages simultaneously with our async queue architecture powered by Celery and Redis.",
              },
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4" />
                  </svg>
                ),
                title: "RAG Context",
                description: "Retrieval-Augmented Generation using LanceDB to provide historical context and improve translation accuracy.",
              },
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
                  </svg>
                ),
                title: "Customizable Pipeline",
                description: "Choose your OCR model, correction model, and LLM. Mix and match to find the perfect combination.",
              },
              {
                icon: (
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                ),
                title: "Archive & History",
                description: "Save all your transcriptions with full metadata. Search, filter, and export your research anytime.",
              },
            ].map((feature) => (
              <div
                key={feature.title}
                className="group p-6 rounded-xl transition-all duration-300 cursor-pointer hover:scale-105"
                style={{
                  background: 'linear-gradient(135deg, rgba(42, 32, 21, 0.8) 0%, rgba(26, 21, 16, 0.8) 100%)',
                  border: '1px solid rgba(201, 162, 39, 0.2)',
                }}
              >
                <div className="w-14 h-14 rounded-lg bg-gradient-to-br from-[#c9a227]/20 to-[#8b7355]/20 flex items-center justify-center mb-4 text-[#c9a227] group-hover:from-[#c9a227]/30 group-hover:to-[#8b7355]/30 transition-all">
                  {feature.icon}
                </div>
                <h3 className="text-xl text-[#c9a227] mb-2" style={{ fontFamily: "'Cinzel', serif" }}>
                  {feature.title}
                </h3>
                <p className="text-[var(--parchment-mid)]" style={{ fontFamily: "'Cormorant Garamond', serif" }}>
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      <section id="how-it-works" className="py-24 px-6 relative">
        <div
          className="absolute inset-0"
          style={{
            background: 'linear-gradient(180deg, transparent 0%, rgba(201, 162, 39, 0.05) 50%, transparent 100%)',
          }}
        />

        <div className="relative max-w-5xl mx-auto">
          <div className="text-center mb-16">
            <h2
              className="text-4xl md:text-5xl text-[#c9a227] mb-4"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              How It Works
            </h2>
            <p className="text-[var(--parchment-mid)] text-lg" style={{ fontFamily: "'Cormorant Garamond', serif" }}>
              From manuscript image to translated text in three simple steps
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                step: "01",
                title: "Upload",
                description: "Drop your manuscript image or paste a URL. We support JPG, PNG, and more.",
              },
              {
                step: "02",
                title: "Process",
                description: "Our AI pipeline extracts text using OCR, then translates with context-aware models.",
              },
              {
                step: "03",
                title: "Review",
                description: "Get your transcription with the original text, translation, and historical context.",
              },
            ].map((item) => (
              <div key={item.step} className="text-center">
                <div
                  className="w-20 h-20 mx-auto mb-6 rounded-full flex items-center justify-center text-3xl font-bold"
                  style={{
                    background: 'linear-gradient(135deg, #c9a227 0%, #8b7355 100%)',
                    color: '#1a1510',
                    fontFamily: "'Cinzel', serif",
                  }}
                >
                  {item.step}
                </div>
                <h3 className="text-2xl text-[#c9a227] mb-3" style={{ fontFamily: "'Cinzel', serif" }}>
                  {item.title}
                </h3>
                <p className="text-[var(--parchment-mid)]" style={{ fontFamily: "'Cormorant Garamond', serif" }}>
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-24 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <div
            className="p-12 rounded-2xl"
            style={{
              background: 'linear-gradient(135deg, rgba(42, 32, 21, 0.9) 0%, rgba(26, 21, 16, 0.9) 100%)',
              border: '1px solid rgba(201, 162, 39, 0.3)',
            }}
          >
            <h2
              className="text-4xl md:text-5xl text-[#c9a227] mb-4"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              Ready to Decode History?
            </h2>
            <p
              className="text-lg text-[var(--parchment-mid)] mb-8 max-w-xl mx-auto"
              style={{ fontFamily: "'Cormorant Garamond', serif" }}
            >
              Join researchers and historians using Interpres to unlock the secrets of medieval manuscripts.
            </p>
            <Link
              href="/scriptorium"
              className="inline-flex items-center gap-2 px-8 py-4 rounded-xl bg-gradient-to-r from-[#c9a227] to-[#8b7355] text-[#1a1510] font-semibold text-lg hover:shadow-xl hover:shadow-[#c9a227]/30 transition-all"
              style={{ fontFamily: "'Cinzel', serif" }}
            >
              Get Started Free
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
              </svg>
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 px-6 border-t border-[#c9a227]/20">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg overflow-hidden shadow-lg">
              <Image
                src="/images/logo.png"
                alt="Interpres Logo"
                width={32}
                height={32}
                className="w-full h-full object-cover"
              />
            </div>
            <span className="text-[#c9a227]" style={{ fontFamily: "'Cinzel', serif" }}>
              Interpres
            </span>
          </div>

          <p className="text-[var(--parchment-mid)] text-sm" style={{ fontFamily: "'Cormorant Garamond', serif" }}>
            © Anno Domini MMXXVI Interpres. BSc Thesis Project.
          </p>

          <div className="flex items-center gap-4">
            <a
              href="https://github.com/whynotkimhari/Interpres"
              target="_blank"
              rel="noopener noreferrer"
              className="text-[#8b7355] hover:text-[#c9a227] transition-colors"
            >
              <svg className="w-6 h-6" fill="currentColor" viewBox="0 0 24 24">
                <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
              </svg>
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
