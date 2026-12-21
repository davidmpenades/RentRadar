import { decodeImage, offscreenRenderPorts, shrinkImage } from "./imagePorts";
import { answerPrepareRequest, createPhotoSession } from "./photoSession";

// Solo lo que usa este Worker de `self`: así no hace falta la biblioteca WebWorker de TypeScript
type WorkerScope = {
  onmessage: ((event: { data: unknown }) => void) | null;
  postMessage(message: unknown, transfer: Transferable[]): void;
};

const scope = self as unknown as WorkerScope;
const session = createPhotoSession({ decode: decodeImage, shrink: shrinkImage, render: offscreenRenderPorts });

scope.onmessage = async (event) => {
  const response = await answerPrepareRequest(session, event.data);
  // La imagen de trabajo se transfiere: el original se queda aquí hasta que se prepare la foto
  scope.postMessage(response, response.type === "opened" ? [response.working] : []);
};
