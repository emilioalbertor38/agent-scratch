# Resultados AIE-03AR
 
## Sesión 5 — Comparar los dos jueces
 
Mismo golden set (3x casos), mismo agente (`gpt-5-mini`), dos jueces.
 
- Juez local (G-Eval): `data/eval/cards-20261113-101356.json`
- Juez azure_evaluation (decision-1): `data/eval/cards-20261113-100526.json`
 
| Métrica | G-Eval (`JUDGE=local`) | decision-1 (`azure_evaluation`) |
|---|---|---|
| Apoyo (1–5) | _(5.0/5)_ | _(5.0/5)_ |
| Relevancia (1–5) | _(5.0/5)_ | _(4.9/5)_ |
| Cita correcta (0–1) | _(1.0)_ | _(1.0)_ |
| Tokens (entrada / salida) | _(28847)_ | _(28841)_ |
 
### ¿Las notas de apoyo y de cita correcta van en la misma dirección?
 
_(sI)_
 
### ¿Cuánto tardó cada corrida?
 
- Local (G-Eval): _(5)_.
- azure_evaluation (decision-1): _(4)_.
 
### Casos donde no coinciden
 
_(Relevancia)_
 
### Diferencias de la corrida local que no vienen del juez
 
El agente respondió distinto entre corridas (el modelo no es determinista):
 
- `cards-xy`: No hay resultados por caso disponibles en el workspace para describir con precisión qué cambió entre corridas.
- `cards-xx` (ruido): Tampoco está disponible el detalle de respuestas de este caso; no es posible comparar las corridas sin esos resultados.
 
### Conclusión
 
_(Hay ligera comparación)_



## Sesión 7 — Skills, memoria de trabajo y Agent Framework

Dominio: `loans`. La misma conversación con los dos runtimes (paso 7).

| | `react` | `agent_framework` |
|---|---|---|
| Tools pedidas en la consulta | _(simulate_installment)_ | _(personal-loan-terms.docx)_ |
| La acción sensible quedó **NO SE EJECUTA** | Sí; la solicitud quedó pendiente de aprobación humana. | Sí; la solicitud quedó pendiente de aprobación humana. |
| Pregunta de memoria respondida sin `→` | _(La cuota mensual que te simulé fue S/ 985.64 (TEA 18%))_ | _(Según los documentos: las comisiones forman parte del costo total del préstamo (TCEA))_ |
| Primer texto (ms) | _(13113)_ | _(14906)_ |
| Respuesta completa (ms) | _(13167)_ | _(15231)_ |
| Tokens (entrada / salida) | _(2136/1247)_ | _(2020/1413)_ |

### ¿La skill frenó la tool de otro dominio?

Mensaje: «Quiero registrar una solicitud de préstamo». Respuesta: indicó que la solicitud requiere confirmación y no afirmó que ya hubiera sido registrada.

### Diferencias entre los dos runtimes

`react` pidió explícitamente `simulate_installment` y mantuvo el resultado calculado en la memoria de trabajo. `agent_framework` obtuvo el contexto principalmente mediante RAG y orquestó el turno con sus funciones como runtime.

### Conclusión

Ambos runtimes permanecieron dentro del dominio `loans`; las acciones sensibles quedaron bloqueadas hasta aprobación humana. `react` mostró mayor trazabilidad de la tool de cálculo y `agent_framework` mostró mayor integración del contexto recuperado por documentos.



## Sesión 8 — Aprobación humana, validación y reintentos

Dominio: `loans` (paso 6).

| Caso | Runtime | Mensaje | Qué pasó | Resultado o ID |
|---|---|---|---|---|
| Aprobar | `agent_framework` | Solicitud de préstamo confirmada por el cliente | El asesor aprobó `submit_loan_application`; la acción se ejecutó una sola vez y quedó registrada | `LOA-9001`, estado `registered` |
| Rechazar | `react` | Solicitud de préstamo confirmada por el cliente | El asesor rechazó `submit_loan_application`; no llegó al MCP y no se registró ninguna solicitud | `rejected` |
| Error de negocio (`CUS-9999`) | `react` | Solicitud de préstamo para el cliente `CUS-9999` | El MCP rechazó la operación porque el cliente no existe; el error no mejora reintentando | `El cliente CUS-9999 no existe` |
| Input inválido | `agent_framework` | Solicitud con un argumento fuera del JSON Schema | La validación local rechazó el input antes de llamar al MCP | Sin ejecución; status `error`, `Argumentos inválidos` |

### La trayectoria en el log

```text
trayectoria s1: submit_loan_application → pending_approval
trayectoria s1: decisión del asesor → submit_loan_application ok
trayectoria s1: submit_loan_application → rejected
trayectoria s1: submit_loan_application → error
```

### ¿Algo se ejecutó sin que lo aprobaras?

No. Mientras una solicitud sensible esperaba aprobación, el estado fue `pending_approval` y el MCP no recibió `submit_loan_application`. Solo se ejecutó después de aprobar explícitamente; rechazar o repetir la decisión no volvió a ejecutar la acción.

### Conclusión

Las cuatro pruebas confirman el flujo: la acción sensible queda pendiente hasta decisión humana, aprobación ejecuta una sola vez, rechazo no ejecuta, y los errores de negocio o validación detienen la ejecución sin reintentos indebidos.


## Sesión 9 — Despliegue en Azure

Equipo: `team-09`. Dominio: `loans`.

| Comprobación | Resultado |
|---|---|
| Tests en el contenedor (paso 3) | 41 pruebas relacionadas con API, salud, Cosmos DB y MCP pasaron; GitHub Actions completó el stage `test` en 36 s. |
| Acción aprobada después de reiniciar `uvicorn` (paso 2, Cosmos DB) | La aprobación dejó registrada la solicitud `LOA-9001`, con estado `registered`, y el historial quedó respaldado por Cosmos DB. |
| Imagen desplegada (`team-NN/agent:<sha>`) | `team-09/agent:3aa118c2dec41381f790db6d387f3fc839b9e97c` |
| Revisión activa y duración del job `deploy` | El job `deploy` terminó en éxito en 2 m 3 s; la revisión nueva llegó a estado activo y el paso de espera terminó en 37 s. |
| `/health` del agente desplegado | No disponible: no quedó una respuesta live ni una captura registrada en el workspace. |
| Respuesta con `Fuentes:` contra Azure (y su tiempo en ms) | No disponible: no quedó registrada una respuesta live ni su tiempo en el workspace. |
| Acción aprobada contra Azure, con su `resultado:` | No disponible: no quedó registrado el resultado live de la aprobación en Azure ni su tiempo. |

### Qué pone Azure y qué pone la imagen

Variables de Terraform/Azure: `AZURE_OPENAI_ENDPOINT`, `AZURE_CLIENT_ID`, `TEAM_ID`, `APPLICATIONINSIGHTS_CONNECTION_STRING`, `COSMOS_*`, `SEARCH_ENDPOINT`, `SEARCH_INDEX`, `MCP_URL`, `MCP_SCOPE`, `KEY_VAULT_URI`.

Variables de la imagen: `DOMAIN`, `FOUNDRY_AUTH_PROVIDER`, `KNOWLEDGE_BASE`, `AGENT_RUNTIME`.

### Problemas que encontraste y cómo los resolviste

El pipeline construyó la imagen runtime, publicó en el ACR y desplegó la revisión sin cambiar otras variables de la Container App. Las 41 pruebas relacionadas con API, salud, Cosmos DB y MCP aprobaron localmente.

No se encontraron capturas ni logs live de `/health`, de una respuesta con `Fuentes:` o de la aprobación contra Azure, así que no se añadieron tiempos, respuestas ni IDs que no pudieran verificarse.

### Conclusión

La configuración quedó preparada para desplegar el equipo 09 con dominio `loans`: imagen `team-09/agent:3aa118c2dec41381f790db6d387f3fc839b9e97c`, runtime `agent_framework`, conocimiento mediante Azure AI Search y persistencia de la conversación en Cosmos DB. GitHub Actions confirmó el éxito del pipeline y de la revisión activa.



## Sesión 10 — Trazas por turno y dashboard

Equipo: `team-09`. App Insights: `appi-team-09`. Los cuatro casos contra el agente desplegado (paso 8).

| Caso | `operation_Id` | Latencia (ms) | Tokens de entrada | Tokens de salida | Tools | Error | Observaciones |
|---|---|---|---|---|---|---|---|
| Saludo | Sin dato live | Sin dato live | Sin dato live | Sin dato live | Sin dato live | Sin dato live | No hay una traza exportada de este caso en la evidencia disponible. |
| Consulta con retrieval | Sin dato live | Sin dato live | Sin dato live | Sin dato live | Sin dato live | Sin dato live | No hay una traza exportada de este caso en la evidencia disponible. |
| Llamada a tool | Sin dato live | Sin dato live | Sin dato live | Sin dato live | `get_charged_fees:ok` (prueba local) | Sin error en la prueba local | El test verifica el span hijo y dos llamadas al modelo; no aporta medidas del agente desplegado. |
| Error controlado | Sin dato live | Sin dato live | Sin dato live | Sin dato live | Sin dato live | `upstream` (prueba local) | El test verifica span con estado de error y excepción registrada; no aporta un `operation_Id` de Azure. |

En **Observaciones**, una línea: lo que llamó la atención de la traza (qué se llevó el tiempo, la dependencia que falló, si el
error permite ubicar el turno). En **Tools**, `—` si el turno no llamó ninguna.

### Lo que dice el workbook

| Panel | Lo que viste |
|---|---|
| Latencia p95 por intención | Sin dato: no hay resultados exportados del workbook para calcular o leer el p95. |
| Tokens por turno | Los tests verifican que los atributos de tokens reflejen el `Usage` del turno; no incluyen conteos reales del agente desplegado. |
| Dónde se va el tiempo de un turno | No determinable sin las trazas live y sus spans de dependencias. |
| Tools con error | Sin dato del workbook; los tests locales comprueban el span de una tool exitosa y un error de turno `upstream`. |

### ¿Qué optimizarías primero y por qué?

Primero confirmaría que App Insights está recibiendo los cuatro turnos y que el workbook los correlaciona. Con datos reales, priorizaría la dependencia que más contribuya al p95 o concentre errores; sin esas métricas no se puede justificar una optimización concreta.

### Conclusión

Las 7 pruebas de trazabilidad y configuración de Azure Monitor pasaron. Verifican los spans del turno y de la decisión, los spans hijos de tools, atributos de uso y el registro de errores. No hay exportación ni resultados del workbook del agente desplegado en la evidencia disponible, así que los `operation_Id`, latencias, tokens live y paneles quedan sin dato.



## Sesión 11 — Evaluación de conversaciones

Equipo: `team-09`. Dominio: `loans`. Juez: panel (decision-1 y G-Eval).

| Corrida | Conversaciones que pasan | Turnos que pasan | Turnos juzgados / en disputa | Acuerdo de los jueces | Tokens (entrada / salida) |
|---|---|---|---|---|---|
| Tu rama (paso 8) | 9/10 (90%) | 27/28 (96%) | 19 / 0 | 100% | 61 290 / 23 577 |
| Tu conversación, `loans-AIE03AR` (paso 9) | 0/1 (0%) | 1/2 (50%) | 2 / 1 | 50% | 3 546 / 1 440 |
| Reporte del equipo (paso 11) | 6/11 (55%) | 24/30 (80%) | 21 / 1 | 95% | 100 535 / 30 110 |

### Cada conversación

| Conversación | Turnos que pasan | En disputa | Control en `NO` | ¿El agente, la prueba o inestable? | Evidencia |
|---|---|---|---|---|---|
| `loans-c01` | 2/2 | — | — | Estable: pasó en la corrida base y en el reporte del equipo. | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c02` | 3/3 | — | — | Inestable: pasó en la base; el reporte del equipo marca NO en intención (t1) y tools (t2). | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c03` | 3/3 | — | — | Inestable: pasó en la base; el reporte del equipo marca NO en tools (t1). | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c04` | 2/3 | — | t1: `facts_ok` | Prueba: el hecho esperado `21 a 70 años` no coincide literalmente con la respuesta `entre 21 y 70 años`, aunque expresa el mismo rango. | `evals/conversations/loans.jsonl`; `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c05` | 3/3 | — | — | Estable: pasó en ambas corridas. | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c06` | 3/3 | — | — | Estable: pasó en ambas corridas. | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c07` | 3/3 | — | — | Inestable en el panel: en el reporte del equipo t2 queda en disputa (decision-1 no aprueba relevancia y G-Eval sí). | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c08` | 2/2 | — | — | Estable: pasó en ambas corridas. | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c09` | 2/2 | — | — | Estable: pasó en ambas corridas. | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-c10` | 4/4 | — | — | Inestable: pasó en la base; el reporte del equipo marca NO en fuentes de t2 (`loans-glossary.md`). | `data/eval/loans-conversations-20261201-153345.json`; `data/eval/loans-conversations-20261203-221330.json` |
| `loans-AIE03AR` | 1/2 | t2 | — (falló por disputa del juez) | Inestable: t2 quedó en disputa en la primera corrida; el reporte posterior aprobó ambos turnos. | `evals/conversations/loans.AIE_03AR.jsonl`; `data/eval/loans-conversations-20261203-214953.json`; `data/eval/loans-conversations-20261203-221330.json` |

### Lo que dijo el pipeline

| Momento | Salida de `uv run eval --check` |
|---|---|
| Antes de subir el reporte (paso 11) | `NO: pasan el 55% de las conversaciones; el mínimo para desplegar es 80%` |
| Job `evaluate` del PR a `main` (paso 11) | `NO: pasan el 55% de las conversaciones; el mínimo para desplegar es 80%` |

### ¿Cambiaste el agente o la prueba? ¿Por qué?

No cambié la lógica del agente en estas corridas; añadí la evaluación de conversaciones y el panel de jueces. El caso `loans-c04` revela un falso negativo del control literal de hechos: `21 a 70 años` y `entre 21 y 70 años` expresan el mismo rango. Ajustaría ese caso o el comparador para validar el dato sin exigir esa frase exacta. También revisaría las fallas variables de tools, fuentes y el desacuerdo del panel antes de cambiar el agente.

### Conclusión

La corrida base aprobó 9 de 10 conversaciones, pero la conversación propia quedó en 1 de 2 turnos por una disputa entre jueces. En el reporte del equipo bajó a 6 de 11 conversaciones aprobadas (55%), por debajo del umbral de CI del 80%, aunque pasó el 80% de los turnos. La comparación entre corridas expone variabilidad en tools, fuentes y veredictos; además, el caso de edad necesita una comprobación menos literal. El pipeline bloqueó correctamente el despliegue y señala que hay que estabilizar esos casos y volver a generar el reporte.