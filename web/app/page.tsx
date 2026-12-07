// Page d'accueil provisoire (phase A) : elle prouve que la chaîne build → tests → CI
// fonctionne. La zone de texte et le lecteur d'animation arrivent en phases C et D.
export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-6 px-6 py-20">
      <h1 className="text-5xl font-bold tracking-tight">CODA</h1>
      <p className="text-xl leading-relaxed">
        Écrivez une phrase en français, CODA la traduit en langue des signes française (LSF),
        signée par un squelette animé.
      </p>
      <p className="rounded-lg border border-amber-600/40 bg-amber-50 px-4 py-3 text-amber-900 dark:bg-amber-950 dark:text-amber-100">
        Prototype en construction : la traduction n&apos;est pas encore disponible.
      </p>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        Les signes viennent de vidéos de vraies signeuses, jamais d&apos;une IA d&apos;image.
      </p>
      {/* Crédit exigé par la licence CC BY des vidéos (voir data/SOURCES.md). */}
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        Merci à Laura Jauvert, dont les{" "}
        <a
          className="underline underline-offset-2"
          href="https://www.youtube.com/@jauvertlaura3387"
          rel="noopener noreferrer"
          target="_blank"
        >
          vidéos LSF
        </a>{" "}
        (licence Creative Commons Attribution) sont la source des signes de CODA.
      </p>
    </main>
  );
}
