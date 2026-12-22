import { es } from "../i18n/es";

const LINK_CLASSES = "inline-flex min-h-11 items-center underline underline-offset-4";

export type PhotoCredit = {
  file: string;
  author: string;
  page: string;
  license: string;
  // Las licencias que obligan a atribuir traen además el título y el enlace a su texto
  title?: string;
  licenseUrl?: string;
};

export type CreditGroup = {
  intro: string;
  credits: readonly PhotoCredit[];
};

// La anotación llega por parámetro: una foto nueva solo exige añadir su entrada
export function PhotoCredits({ groups }: { groups: readonly CreditGroup[] }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-xl font-bold">{es.legal.credits.title}</h2>
      {groups.map((group) => (
        <div key={group.intro} className="flex flex-col gap-2">
          <p>{group.intro}</p>
          <ul>
            {group.credits.map((entry) => (
              <li key={entry.file}>
                {entry.title && `«${entry.title}», `}
                <a href={entry.page} rel="noreferrer" className={`${LINK_CLASSES} font-semibold`}>
                  {entry.author}
                </a>{" "}
                (
                {entry.licenseUrl ? (
                  <a href={entry.licenseUrl} rel="noreferrer" className={LINK_CLASSES}>
                    {entry.license}
                  </a>
                ) : (
                  entry.license
                )}
                )
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
