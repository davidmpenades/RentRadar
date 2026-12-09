export type LegalSection = {
  title: string;
  paragraphs: readonly string[];
  items?: readonly string[];
};

// Todo texto se pinta como texto: nunca como marcado
export function LegalSections({ sections }: { sections: readonly LegalSection[] }) {
  return sections.map((section) => (
    <section key={section.title} className="flex flex-col gap-2">
      <h2 className="text-xl font-bold">{section.title}</h2>
      {section.paragraphs.map((paragraph) => (
        <p key={paragraph}>{paragraph}</p>
      ))}
      {section.items && (
        <ul className="list-disc pl-6">
          {section.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
    </section>
  ));
}
