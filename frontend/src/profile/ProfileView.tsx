import { es } from "../i18n/es";

// Solo marcado: el acceso y las peticiones los decide la página
export function ProfileView({ email }: { email: string }) {
  return (
    <div className="h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-6 p-4">
        <h1 className="text-3xl font-bold text-balance">{es.profile.title}</h1>
        <section className="flex flex-col gap-2">
          <h2 className="text-xl font-bold">{es.profile.account}</h2>
          <dl>
            <dt className="text-sm text-muted">{es.profile.email}</dt>
            <dd className="wrap-anywhere">
              <bdi>{email}</bdi>
            </dd>
          </dl>
        </section>
      </main>
    </div>
  );
}
