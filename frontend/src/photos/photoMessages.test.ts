import { describe, expect, it } from "vitest";

import apiSource from "../../../backend/apps/core/api.py?raw";
import imagingSource from "../../../backend/apps/photos/imaging.py?raw";
import rulesSource from "../../../backend/apps/photos/rules.py?raw";
import servicesSource from "../../../backend/apps/photos/services.py?raw";
import uploadSource from "../../../backend/apps/photos/upload.py?raw";
import viewsSource from "../../../backend/apps/photos/views.py?raw";
import { PHOTO_FAILURE_CODES, type PhotoFailureCode } from "../api/assetPhotos";
import { es } from "../i18n/es";
import { photoMessage, PHOTO_MESSAGE_CODES, type PhotoAction } from "./photoMessages";

const ACTIONS: PhotoAction[] = ["retry", "wait", "chooseAnother", "signIn", "check", "none"];

// Literales de los ficheros de fotos que parecen códigos, sin los nombres de campo ni de parámetro
const NOT_A_CODE = new Set([
  "asset__",
  "asset__public_id",
  "asset_id",
  "photo_id",
  "crop_left",
  "crop_top",
  "crop_width",
  "crop_height",
  // Solo lo da la vista previa, que este cliente no usa
  "file_preview_unsupported",
]);

function photoCodesInBackend(): string[] {
  const sources = [rulesSource, imagingSource, servicesSource, uploadSource, viewsSource];
  const found = sources.flatMap((source) => [...source.matchAll(/"((?:file|crop|image|field|photo|asset)_[a-z_]+)"/g)].map((match) => match[1]!));
  return [...new Set(found)].filter((code) => !NOT_A_CODE.has(code));
}

function apiErrorCodes(): string[] {
  const block = /ERROR_CODES = frozenset\(\s*\{([^}]*)\}/.exec(apiSource)?.[1] ?? "";
  return [...block.matchAll(/"([a-z_]+)"/g)].map((match) => match[1]!);
}

// Códigos del contrato general que una escritura de fotos nunca recibe como causa propia
const GENERAL_CODES_WITHOUT_OWN_MESSAGE = new Set([
  "invalid_parameters",
  "zone_inverted",
  "zone_too_large",
  "method_not_allowed",
  "bad_request",
  "invalid_fields",
  "invalid_request",
  "asset_limit_reached",
  "photos_required",
]);

describe("los códigos del contrato", () => {
  it("el cliente conoce todos los códigos de error de entrada del backend de fotos", () => {
    const known: readonly string[] = PHOTO_FAILURE_CODES;
    const backend = photoCodesInBackend();

    expect(backend.length).toBeGreaterThan(15);
    expect(backend.filter((code) => !known.includes(code))).toEqual([]);
  });

  it("y los de la API general, salvo los que una foto nunca recibe", () => {
    const known: readonly string[] = PHOTO_FAILURE_CODES;
    const general = apiErrorCodes();

    expect(general.length).toBeGreaterThan(10);
    expect(general.filter((code) => !known.includes(code) && !GENERAL_CODES_WITHOUT_OWN_MESSAGE.has(code))).toEqual([]);
  });

  it("no se queda con códigos que el backend ya no manda", () => {
    const backend = new Set([...photoCodesInBackend(), ...apiErrorCodes()]);
    const clientOnly = new Set(["network", "timeout", "invalid_response", "unrecognized"]);

    expect(PHOTO_FAILURE_CODES.filter((code) => !backend.has(code) && !clientOnly.has(code))).toEqual([]);
  });
});

describe("photoMessage", () => {
  it("tiene un mensaje y una acción para cada código del contrato, de la preparación y de la respuesta perdida", () => {
    expect(PHOTO_MESSAGE_CODES).toEqual(expect.arrayContaining([...PHOTO_FAILURE_CODES, "unreadable", "cannotPrepare", "lost"]));
    for (const code of PHOTO_MESSAGE_CODES) {
      const message = photoMessage({ code, retryAfterSeconds: 10 });
      expect(message.text.trim().length, code).toBeGreaterThan(10);
      expect(ACTIONS, code).toContain(message.action);
      expect(message.text, code).not.toMatch(/[{}]/);
    }
  });

  it("cada código tiene su mensaje propio salvo los dos genéricos", () => {
    const texts = PHOTO_MESSAGE_CODES.map((code) => photoMessage({ code, retryAfterSeconds: 10 }).text);
    const generic = new Set([photoMessage({ code: "unrecognized" }).text, photoMessage({ code: "invalid_response" }).text]);

    for (const code of PHOTO_MESSAGE_CODES) {
      const text = photoMessage({ code, retryAfterSeconds: 10 }).text;
      const same = texts.filter((other) => other === text).length;
      if (code === "unrecognized" || code === "invalid_response") continue;
      expect(generic.has(text), code).toBe(false);
      expect(same, code).toBe(1);
    }
  });

  it("un código que el cliente no conoce da el mensaje genérico", () => {
    const unknown = photoMessage({ code: "codigo_nuevo_del_servidor" } as never);

    expect(unknown).toEqual(photoMessage({ code: "unrecognized" }));
  });

  it("un código heredado del prototipo de objetos no se toma por uno conocido", () => {
    expect(photoMessage({ code: "constructor" } as never)).toEqual(photoMessage({ code: "unrecognized" }));
    expect(photoMessage({ code: "__proto__" } as never)).toEqual(photoMessage({ code: "unrecognized" }));
  });

  it.each([
    ["file_required", "chooseAnother"],
    ["file_too_large", "chooseAnother"],
    ["file_corrupt", "chooseAnother"],
    ["file_format_unsupported", "chooseAnother"],
    ["file_unprocessable", "chooseAnother"],
    ["image_too_large", "chooseAnother"],
    ["crop_too_small", "chooseAnother"],
    ["payload_too_large", "chooseAnother"],
    ["unreadable", "chooseAnother"],
    ["photo_limit_reached", "none"],
    ["cannotPrepare", "none"],
    ["not_authenticated", "signIn"],
    ["csrf_failed", "signIn"],
    ["throttled", "wait"],
    ["service_busy", "retry"],
    ["internal_error", "retry"],
    ["network", "retry"],
    ["timeout", "retry"],
    ["lost", "check"],
  ] as [PhotoFailureCode | "unreadable" | "cannotPrepare" | "lost", PhotoAction][])("«%s» propone la acción %s", (code, action) => {
    expect(photoMessage({ code }).action).toBe(action);
  });

  it("la espera se dice en segundos y, si es larga, en minutos", () => {
    expect(photoMessage({ code: "throttled", retryAfterSeconds: 10 }).text).toContain("10 s");
    expect(photoMessage({ code: "throttled", retryAfterSeconds: 90 }).text).toContain("90 s");
    expect(photoMessage({ code: "throttled", retryAfterSeconds: 91 }).text).toContain("2 min");
    expect(photoMessage({ code: "throttled", retryAfterSeconds: 3600 }).text).toContain("60 min");
  });

  it("sin espera conocida el límite de tasa da un mensaje sin cifras", () => {
    const text = photoMessage({ code: "throttled" }).text;

    expect(text).not.toMatch(/\d/);
    expect(text).not.toMatch(/[{}]/);
  });

  it("el mensaje de la respuesta perdida avisa de que la foto pudo guardarse", () => {
    expect(photoMessage({ code: "lost" }).text).toMatch(/pudo guardarse|puede haberse guardado/);
  });

  it("el mensaje de una foto ilegible dice que el navegador no puede leerla", () => {
    expect(photoMessage({ code: "unreadable" }).text).toMatch(/no puede leer/i);
  });

  it("los mensajes nunca llevan el nombre del fichero, ni aunque el fallo lo traiga", () => {
    for (const code of PHOTO_MESSAGE_CODES) {
      const message = photoMessage({ code, retryAfterSeconds: 10, fileName: "IMG_2043 casa de Ana.jpg" } as never);
      expect(message.text).not.toContain("IMG_2043");
      expect(message.text).not.toContain("Ana");
    }
  });

  it("todos los textos nuevos viven en es.ts", () => {
    for (const code of PHOTO_MESSAGE_CODES) {
      const text = photoMessage({ code, retryAfterSeconds: 10 }).text;
      const own = Object.values(es.photos.messages).some((value) => text === value || text === value.replace("{wait}", "10 s"));
      expect(own, code).toBe(true);
    }
  });
});
