# Tareas 020 — Paneles plegables
Spec: specs/020-collapsible-panels/spec.md · Plan: specs/020-collapsible-panels/plan.md

Orden de cada tarea con código (T1 a T7 y T9):
1. Se escriben solo los tests y se ejecutan.
2. Se devuelve el rojo: cada test que falla, con la razón por la que falla, y la lista de los tests que pasan sin implementar, con el motivo de cada uno, demostrado con una mutación (sobre copias, con sha256 antes y después, sin tocar ficheros versionados).
3. PARA hasta el OK expreso del responsable. No se implementa nada antes.
4. Con el OK, el código mínimo hasta el verde y la verificación de la tarea.

Verificación de cada tarea: `npx vitest run`, `npm run build` y `npx eslint <ficheros tocados>`, desde `frontend/`. Las comprobaciones de navegador necesitan el stack levantado, que no se arranca sin orden.

Antes de proponer cada commit:
- `git add` por ruta exacta, nunca con `.` ni `-A`. La casilla `[x]` de la tarea va dentro del commit de la propia tarea, no en uno aparte.
- `git diff --cached --name-status`: solo las rutas de la tarea.
- Comprobaciones con el patrón de rutas personales que da el responsable, fuera del repositorio, sin distinguir mayúsculas y con `grep -niE`. Cada una, en una orden aparte y con su salida a un fichero antes de leerla: sobre cada fichero de la tarea, sobre `git diff --cached`, sobre el mensaje y sobre `git log dev..HEAD -p --format=`. Se devuelve cada línea encontrada, no solo el conteo.
- Aparte, y sobre esos mismos cuatro, la revisión línea a línea del nombre de la herramienta.
- Coincidencias en líneas borradas que ya estaban en dev: admitidas. En líneas añadidas: 0, salvo las que el responsable admita expresamente. Cualquier otra: se para sin commit y sin reescribir historial.
- Diff completo a la vista y OK expreso. Un commit cada vez; después, `git log --oneline -3`.

Sin push, PR ni merge. Sin migrate ni acceso a la base de datos de desarrollo.

- [x] **T1. Lógica del estado de plegado.** RF-13, RF-15
  - Qué: `frontend/src/state/foldState.ts` y `foldState.test.ts`. Primero el test: la regla con las medidas de 375 × 667 (no tapa), 667 × 375 (tapa) y 1280 × 800 (no tapa), el límite de 521 y 522 px de alto a 899 px de ancho, el estado inicial, las transiciones de la acción `zoneResized` (no tapaba y tapa pliega; tapa y tapa no cambia; tapa y no tapa no despliega), la secuencia de 899 × 450 (barra plegada y panel desplegado; desplegar la barra pliega el panel; volver a plegarla no lo despliega), una secuencia larga de pulsaciones (queda la paridad), el reinicio y que la fórmula de la altura del panel coincide con `--panel-height` de `index.css` leído como texto.
  - Commit: `feat(map): add fold state rules`
  - Hecho cuando: los tests nuevos fallan antes por la función que falta y pasan después; vitest, build y eslint en verde; la regla da plegado a 667 × 375 y desplegado a 375 × 667 con las medidas de la spec.

- [x] **T2. El círculo de plegado.** RF-1, RF-2, RF-3, RF-7
  - Qué: `frontend/src/ui/FoldButton.tsx` y `FoldButton.test.ts`, `frontend/src/styles/fold.css`, importación y variables en `frontend/src/styles/index.css`, y los textos en `frontend/src/i18n/es.ts`. Primero el test: `aria-expanded` en cada estado, nombre fijo («Filtros» y «Resultados») que no cambia, sentido del chevron por pieza, estado y disposición, y punto con descripción accesible solo con la barra plegada y filtros aplicados. `fold.css` trae el círculo de 28 px, la zona de 44 px, el desfase del anillo de foco global (no declara outline propio), el giro de 200 ms y su anulación con movimiento reducido en cada regla con transición (un test lo lee como texto).
  - Commit: `feat(ui): add the fold button`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde; el componente todavía no se monta en la página.

- [x] **T3. Barra de filtros plegable.** RF-5, RF-6, RF-7, RF-8, RF-11, RF-12
  - Qué: `frontend/src/pages/MapPage.tsx`: estado con el reductor de T1, montaje del círculo de la barra y de la barra solo desplegada, y el punto con los filtros aplicados. Además, `frontend/src/state/foldView.ts` y su test (qué se monta y si hay filtros aplicados), `data-piece` y `layout` opcional en `FoldButton.tsx`, las reglas de la barra en `fold.css` y su test, que lee también las clases de `FilterBar.tsx` de las que salen las dos variables. Primero, las comprobaciones que se pueden hacer en vitest sobre lo que se extraiga (filtros que no cambian al plegar); el resto, en navegador. El círculo se coloca como dice el plan (la zona pulsable empieza en el borde inferior de los chips) y se monta justo después de la barra y antes de `MapView`.
  - Commit: `feat(map): make the filter bar collapsible`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador, a 375 × 667 y a 1280 × 800: la zona del mapa gana 108 px y 64 px (±1), el lienzo mide lo mismo que su contenedor, sin banda vacía, la zona pulsable del círculo no corta ningún chip, la atribución ni el zoom, los filtros siguen aplicados con la barra plegada y plegar la barra hace una sola petición de bienes; consola sin errores.

- [x] **T4. Panel plegable.** RF-2, RF-9, RF-10
  - Qué: `frontend/src/panel/ResultsPanel.tsx` y `ResultsPanel.test.ts`, y el montaje del círculo del panel en `MapPage.tsx`. Primero el test: plegado, el marcado no tiene tarjetas ni botones de acción pero sí la región de estado con su texto, y lleva `data-folded`; desplegado, como hoy (se reescriben las comprobaciones de la clase de altura y de las esquinas). Después, el panel plegado queda oculto a la vista y la región sigue montada.
  - Commit: `feat(panel): make the results panel collapsible`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde; en el navegador, plegar el panel no hace ninguna petición ni cambia el tamaño del mapa, el árbol de accesibilidad solo contiene el círculo y la región de estado, y un error simulado no despliega el panel.

- [x] **T5. Estado inicial y cambios de tamaño.** RF-13
  - Qué: `frontend/src/pages/MapPage.tsx`: medir la zona del mapa y el tamaño de la `rem` al montar (antes de pintar) y observar el tamaño de la zona del mapa (cambia por la ventana y por plegar o desplegar la barra), y enviar al reductor `start` al montar y `zoneResized` en cada cambio. Primero el test de T1 ampliado con las medidas reales que se pasan.
  - Commit: `feat(map): fold the panel when it would cover map controls`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador, a 375 × 667 y 1280 × 800 todo desplegado, a 667 × 375 el panel plegado sin ningún control tapado; con 899 px de ancho, 521 px de alto plegado y 522 px desplegado; girando de 375 × 667 a 667 × 375 el panel se pliega y al volver sigue plegado; a 899 × 450, con la barra plegada y el panel desplegado, desplegar la barra pliega el panel y volver a plegarla no lo despliega; consola sin errores.

- [x] **T6. El aviso flotante sigue a los círculos y a los controles.** RF-14
  - Qué: `frontend/src/styles/notice.css`, `frontend/src/map/useFreeZoneTop.ts` y `frontend/src/app/LogoutNotice.test.ts`. Primero el test de las reglas de anclaje leídas como texto: con el panel plegado y desplegado, por debajo de 900 px y desde 900 px, y que `.notice-card[data-open]` sigue. Después, el CSS y la observación del contenedor del mapa en `useFreeZoneTop`, con la comprobación de que sigue funcionando sin mapa.
  - Commit: `feat(notice): anchor the notice to the fold buttons and map controls`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde; en el navegador, con el aviso visible, a los tres anchos y en las cuatro combinaciones de barra y panel, el aviso no corta ningún control del mapa ni, con zona libre suficiente, ningún círculo; `--free-top` sigue a los controles al plegar la barra; la entrada y el registro siguen mostrando el aviso.

- [x] **T7. Fallo del estilo y reintento.** RF-15
  - Qué: `frontend/src/pages/MapPage.tsx` y `frontend/src/map/MapView.tsx`: con el estilo fallido no se montan círculos; si el foco estaba en uno, «Reintentar» lo recibe al montarse; tras el reintento con éxito, el reductor `reset` con las medidas nuevas. Primero el test del reinicio en `foldState.test.ts`.
  - Commit: `feat(map): reset the folds and focus retry after a style failure`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador, con el estilo bloqueado, no hay círculos, el foco no cae en `body` y, tras un «Reintentar» con éxito, los círculos vuelven con el estado de un arranque nuevo aunque antes hubiera algo plegado.

- [x] **T8. Validación en navegador.** RF-1 a RF-15
  - Qué: `specs/020-collapsible-panels/validation.md` y, al terminar, `/sdd-validate` sobre él. Recorrido RF por RF con el MCP de Chrome DevTools a 375 × 667, 667 × 375, 1280 × 800, 899 y 900 px, con las medidas de círculos, controles del mapa, lienzo, peticiones y aviso, el contraste, el recorrido solo con teclado y su orden de Tab, el almacenamiento vacío, el movimiento reducido y la consola sin errores. Se registran también las medidas de los controles a cada ancho frente a los 118 px, el criterio nuevo de RF-1: con la barra plegada y desplegada, la zona pulsable no corta ningún chip, la atribución, el zoom ni la zona del círculo del panel, y el círculo visible no corta ningún chip, con las medidas de referencia de la spec. Veredicto: la spec se cumple o no y qué falta.
  - Commit: `docs(spec-020): record the validation`
  - Hecho cuando: cada RF tiene su prueba o su verificación registrada con su resultado, y el veredicto está escrito; lo que no se cumple (y por qué) queda dicho sin matizar.

- [x] **T9. Contorno de dos tonos y anillo centrado (D-14).** RF-1, RF-2, RF-4
  - Qué: `frontend/src/styles/fold.test.ts` y `frontend/src/styles/fold.css`. Primero el test, con el CSS leído como texto igual que los actuales: el halo blanco de 2 px alrededor del círculo y el anillo de foco dibujado en el círculo visible (color y grosor leídos del anillo global de `index.css`), pegado al halo, con el botón sin anillo propio y sin que ninguno pase del radio 18 px, y la posición del círculo de la barra con las cifras nuevas (círculo 4 px por debajo del borde superior de su zona). Se quitan los tests del desfase de -6 px del anillo del botón que ya no aplican. Si el rojo es el esperado y cada test que pasa sin implementar cae con una mutación, se sigue sin esperar el OK; si no, se para. La implementación toca solo `fold.css`: el anillo pasa del botón al círculo visible y el círculo de la barra baja 4 px dentro de su zona.
  - Commit: `fix(map): center the focus ring on the fold circles and add a white halo`
  - Hecho cuando: vitest (suite entera), `npm run build` y `npx eslint` de lo tocado, en verde; en el navegador, con el método de «Borde y anillo contra el mapa real» de la validación (corona de 14,5 a 20 px, las 12 combinaciones, con y sin bienes, movimiento reducido emulado): borde o halo de 3:1 como mínimo en cada píxel; con foco, anillo contra halo de 3:1 como mínimo; centro del anillo medido por píxeles a ±1 px del círculo visible en los dos círculos, desplegados y plegados, en los cinco anchos, con los 36 sectores visibles salvo donde los tape otra pieza, y sin un segundo anillo centrado en la zona; distancia del radio 18 px a los chips y a la parte de arriba de la zona del mapa medida en los cinco anchos y los dos estados, sin solape (desde 900 px, también la cuenta con los chips en 110, marcada como cuenta; si se solapa, se para); zona del aviso y `--free-top` sin cambios; una captura de cada combinación, fuera del repositorio.

- [ ] **T10. Cierre.** —
  - Empieza solo cuando la T9 está hecha, `/sdd-validate` ha pasado sin bloqueantes sobre `validation.md` y el responsable lo ha aprobado.
  - Qué: dos commits, uno por fichero. `specs/020-collapsible-panels/spec.md`: «Estado: implementada» (`docs(spec-020): mark as implemented`). `MEMORY.md`: la 020 pasa a cerrada, la hoja de ruta sigue con la 012 y se anotan los aprendizajes de la spec, máximo unas 50 líneas (`docs: record spec 020 in the project memory`).
  - Hecho cuando: el veredicto de la validación es afirmativo y está aprobado, la spec dice «implementada» y `MEMORY.md` refleja el estado, sin datos sensibles y dentro del límite de líneas.
