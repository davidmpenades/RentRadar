import { es } from "../i18n/es";

export type PhotoCredit = {
  file: string;
  author: string;
  page: string;
  license: string;
};

// La anotación llega por parámetro: una foto nueva solo exige añadir su entrada
export function PhotoCredits({ credits }: { credits: readonly PhotoCredit[] }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-xl font-bold">{es.legal.credits.title}</h2>
      <p>{es.legal.credits.intro}</p>
      <ul>
        {credits.map((entry) => (
          <li key={entry.file}>
            <a
              href={entry.page}
              rel="noreferrer"
              className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4"
            >
              {entry.author}
            </a>{" "}
            ({entry.license})
          </li>
        ))}
      </ul>
    </section>
  );
}
