// Geometría pura del marco 4:3. «shown» es la imagen tal como se ve en el editor (ya girada);
// «bitmap» es la imagen orientada sin girar, que es la que se descodifica y se dibuja.
export type Size = { width: number; height: number };
export type Rect = { x: number; y: number; width: number; height: number };
export type Frame = Rect;
export type Turns = 0 | 1 | 2 | 3;
// Matriz de canvas: [a, b, c, d, e, f] con X = a·u + c·v + e e Y = b·u + d·v + f
export type Matrix = readonly [number, number, number, number, number, number];

// El mínimo que acepta el servidor, en píxeles del original orientado
export const MIN_FRAME_WIDTH = 400;
export const MIN_FRAME_HEIGHT = 300;
export const MAX_OUTPUT_WIDTH = 1600;

// Con el ancho múltiplo de 4 el alto es entero y el 4:3 es exacto
const roundDownToFour = (value: number) => Math.floor(value / 4) * 4;
const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

export function rotatedSize(size: Size, turns: Turns): Size {
  return turns % 2 === 0 ? { ...size } : { width: size.height, height: size.width };
}

export function canEdit(shown: Size): boolean {
  return shown.width >= MIN_FRAME_WIDTH && shown.height >= MIN_FRAME_HEIGHT;
}

function largestFrameWidth(shown: Size): number {
  return roundDownToFour(Math.min(shown.width, (shown.height * 4) / 3));
}

export function initialFrame(shown: Size): Frame {
  const width = largestFrameWidth(shown);
  const height = (width * 3) / 4;
  return {
    x: Math.floor((shown.width - width) / 2),
    y: Math.floor((shown.height - height) / 2),
    width,
    height,
  };
}

export function moveFrame(frame: Frame, dx: number, dy: number, shown: Size): Frame {
  return {
    ...frame,
    x: clamp(Math.round(frame.x + dx), 0, shown.width - frame.width),
    y: clamp(Math.round(frame.y + dy), 0, shown.height - frame.height),
  };
}

// Cambia el tamaño alrededor del centro; si al crecer se sale por un borde, se desplaza para seguir dentro
export function resizeFrame(frame: Frame, requestedWidth: number, shown: Size): Frame {
  const width = Math.min(Math.max(roundDownToFour(requestedWidth), MIN_FRAME_WIDTH), largestFrameWidth(shown));
  const height = (width * 3) / 4;
  const centerX = frame.x + frame.width / 2;
  const centerY = frame.y + frame.height / 2;
  return {
    x: clamp(Math.round(centerX - width / 2), 0, shown.width - width),
    y: clamp(Math.round(centerY - height / 2), 0, shown.height - height),
    width,
    height,
  };
}

export function isValidFrame(frame: Frame, shown: Size): boolean {
  const { x, y, width, height } = frame;
  if (![x, y, width, height].every(Number.isInteger)) return false;
  return (
    4 * height === 3 * width &&
    width >= MIN_FRAME_WIDTH &&
    height >= MIN_FRAME_HEIGHT &&
    x >= 0 &&
    y >= 0 &&
    x + width <= shown.width &&
    y + height <= shown.height
  );
}

// Un cuarto de vuelta a derechas; el marco se reinicia en la imagen girada
export function rotateQuarter(turns: Turns, bitmap: Size): { turns: Turns; frame: Frame } {
  const next = ((turns + 1) % 4) as Turns;
  return { turns: next, frame: initialFrame(rotatedSize(bitmap, next)) };
}

// El rectángulo del bitmap sin girar que queda bajo el marco de la imagen girada
export function sourceRect(frame: Frame, turns: Turns, bitmap: Size): Rect {
  const { x, y, width, height } = frame;
  switch (turns) {
    case 0:
      return { x, y, width, height };
    case 1:
      return { x: y, y: bitmap.height - x - width, width: height, height: width };
    case 2:
      return { x: bitmap.width - x - width, y: bitmap.height - y - height, width, height };
    case 3:
      return { x: bitmap.width - y - height, y: x, width: height, height: width };
  }
}

export function outputSize(frame: Frame): Size {
  const width = Math.min(MAX_OUTPUT_WIDTH, roundDownToFour(frame.width));
  return { width, height: (width * 3) / 4 };
}

function rotationMatrix(turns: Turns, bitmap: Size): Matrix {
  switch (turns) {
    case 0:
      return [1, 0, 0, 1, 0, 0];
    case 1:
      return [0, 1, -1, 0, bitmap.height, 0];
    case 2:
      return [-1, 0, 0, -1, bitmap.width, bitmap.height];
    case 3:
      return [0, -1, 1, 0, 0, bitmap.width];
  }
}

// Lleva un píxel del bitmap sin girar a su sitio en el lienzo de salida: gira, recorta el marco y escala
export function renderTransform(frame: Frame, turns: Turns, bitmap: Size, outputWidth: number): Matrix {
  const scale = outputWidth / frame.width;
  const [a, b, c, d, e, f] = rotationMatrix(turns, bitmap);
  return [scale * a, scale * b, scale * c, scale * d, scale * (e - frame.x), scale * (f - frame.y)];
}

// Lo que la persona está ajustando: el marco va en píxeles de la imagen ya girada
export type EditorState = { size: Size; turns: Turns; frame: Frame };

export type EditorAction = { type: "move"; dx: number; dy: number } | { type: "resize"; width: number } | { type: "rotate" };

export function initialEditor(size: Size): EditorState {
  return { size, turns: 0, frame: initialFrame(size) };
}

// Una imagen estrecha puede no admitir el marco mínimo al ponerla de lado
export function canRotate({ size, turns }: EditorState): boolean {
  return canEdit(rotatedSize(size, ((turns + 1) % 4) as Turns));
}

export function editorReducer(state: EditorState, action: EditorAction): EditorState {
  const shown = rotatedSize(state.size, state.turns);
  switch (action.type) {
    case "move":
      return { ...state, frame: moveFrame(state.frame, action.dx, action.dy, shown) };
    case "resize":
      return { ...state, frame: resizeFrame(state.frame, action.width, shown) };
    case "rotate":
      return canRotate(state) ? { ...state, ...rotateQuarter(state.turns, state.size) } : state;
  }
}

const LONG_STEP = 10;

// El paso de tamaño es múltiplo de 4: si no, el redondeo del marco se lo comería
export function resizeStep(shown: Size): number {
  return Math.max(4, roundDownToFour(shown.width / 20));
}

export function frameKeyAction(key: string, shiftKey: boolean, { size, turns, frame }: EditorState): EditorAction | null {
  const shown = rotatedSize(size, turns);
  const step = Math.max(1, Math.round(shown.width / 100)) * (shiftKey ? LONG_STEP : 1);
  switch (key) {
    case "ArrowLeft":
      return { type: "move", dx: -step, dy: 0 };
    case "ArrowRight":
      return { type: "move", dx: step, dy: 0 };
    case "ArrowUp":
      return { type: "move", dx: 0, dy: -step };
    case "ArrowDown":
      return { type: "move", dx: 0, dy: step };
    case "+":
    case "=":
      return { type: "resize", width: frame.width + resizeStep(shown) };
    case "-":
      return { type: "resize", width: frame.width - resizeStep(shown) };
    default:
      return null;
  }
}
