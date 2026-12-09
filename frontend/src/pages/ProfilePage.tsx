import { useEffect } from "react";

import { profileAccess } from "../profile/profileState";
import { ProfileView } from "../profile/ProfileView";
import { useSession } from "../session/SessionProvider";

export function ProfilePage({ onLeave }: { onLeave: () => void }) {
  const session = useSession();
  const access = profileAccess(session.status);

  // Sin sesión se va a la entrada sin dejar el perfil en el historial
  useEffect(() => {
    if (access === "leave") onLeave();
  }, [access, onLeave]);

  if (access !== "show" || session.email === null) return null;
  return <ProfileView email={session.email} />;
}
