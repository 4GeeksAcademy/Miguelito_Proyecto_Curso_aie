# Plan de pruebas de autenticación: AUTH-088

## Alcance y ejecución

La fase posterior implementará pruebas unitarias de reglas de negocio reales, sin probar la serialización HTTP ni los detalles internos de FastAPI. Se invocarán directamente los servicios, las dependencias y, cuando contengan lógica propia, las funciones de las rutas con dependencias explícitas. El login se cubrirá mediante `_authenticate` y la generación del token, no simulando objetos `Request`.

Ejecutar desde `services/api/`; pytest incorpora la raíz del repositorio para los imports de `services.api`:

```bash
cd services/api
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run pytest
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 COVERAGE_FILE=/tmp/healthcore-auth-phase3.coverage uv run pytest --cov=services.api.auth_dependencies --cov=services.api.auth_schemas --cov=services.api.password_reset_service --cov=services.api.profile_service --cov=services.api.routes.auth --cov=services.api.security --cov=services.api.user_service --cov-report=term --cov-fail-under=70
```

Las pruebas definen una `SECRET_KEY` de prueba si no existe otra en el entorno; no utilizar secretos reales. Las dependencias `pytest`, `pytest-cov` y `httpx` están declaradas en el grupo de desarrollo del proyecto; las pruebas unitarias de autenticación no necesitan un cliente HTTP. Para instalar las dependencias en un entorno nuevo, ejecutar `uv sync` desde `services/api/`.

Las utilidades compartidas de autenticación y perfil también cuentan con pruebas Jest. Desde la raíz del repositorio:

```bash
npm --prefix packages/shared install --package-lock=false
npm --prefix packages/shared test -- --coverage --runInBand --coverageDirectory=/tmp/healthcore-auth-jest-coverage
```

## Archivos de pruebas

- `services/api/tests/conftest.py`: tablas TinyDB aisladas en memoria y usuario de prueba.
- `services/api/tests/test_register.py`: registro, hash, duplicados, validación, roles y reversión ante fallos.
- `services/api/tests/test_login.py`: credenciales correctas e incorrectas, normalización, usuario inactivo y contraseña vacía.
- `services/api/tests/test_token.py`: hash de contraseñas, JWT de acceso, expiración, sujetos inválidos y rechazo de tokens de recuperación.
- `services/api/tests/test_password_reset.py`: solicitud y envío simulado, tokens de un solo uso, expiración, restablecimiento y cambio de contraseña.
- `services/api/tests/test_me.py`: identidad y perfil propios, actualizaciones, perfiles ausentes y validación de campos.
- `services/api/test_incidents_api.py`: pruebas existentes de incidencias; su fixture crea ahora el usuario autenticado en memoria.
- `packages/shared/http-client.test.ts`: almacenamiento de tokens, solicitudes protegidas y públicas, redirección y errores de red.
- `packages/shared/auth-client.test.ts`: login, registro, validación de respuestas y estado de sesión.
- `packages/shared/profile-client.test.ts`: lectura y actualización del perfil, sesión ausente y errores.
- `packages/shared/auth-test-support.ts`: navegador y almacenamiento simulados reutilizados por las pruebas Jest.

## Resultados de cobertura

Verificación de AUTH-088: **50 pruebas aprobadas**, una advertencia de deprecación de Starlette y **73,35 %** de cobertura conjunta de los siete módulos seleccionados. Este porcentaje no implica que cada archivo individual alcance el 70 %.

| Módulo Python | Cobertura de sentencias |
| --- | ---: |
| `auth_dependencies.py` | 89 % |
| `auth_schemas.py` | 97 % |
| `password_reset_service.py` | 83 % |
| `profile_service.py` | 80 % |
| `routes/auth.py` | 70 % |
| `security.py` | 91 % |
| `user_service.py` | 51 % |

Última verificación de Jest: **3 suites y 29 pruebas aprobadas**, con **95,74 %** de sentencias, **93,75 %** de ramas, **94,44 %** de funciones y **97,26 %** de líneas en los tres clientes compartidos.

## API-042: incidencias y proveedores

`services/api/tests/test_incidents_unit.py` prueba la creación, búsqueda, filtros, resumen y transiciones de estado de incidencias. `services/api/tests/test_suppliers.py` cubre creación, búsqueda, filtros, cambios de tarifa y estado, y eliminación de proveedores. Ambas suites usan TinyDB aislada en memoria e incluyen caminos felices, límites y fallos.

Desde la raíz del repositorio:

```bash
cd services/api
PYTHONDONTWRITEBYTECODE=1 COVERAGE_FILE=/tmp/healthcore-api042.coverage uv run pytest -q tests/test_suppliers.py tests/test_incidents_unit.py --cov=services.api.routes.suppliers --cov=services.api.routes.incidents --cov=services.api.models --cov=services.api.incidents --cov-report=term-missing --cov-fail-under=60
```

Resultado: **34 pruebas aprobadas** y **91,36 %** de cobertura conjunta. Cobertura por módulo: `routes/suppliers.py` 93 %, `routes/incidents.py` 91 %, `models.py` 95 % e `incidents.py` 89 %. La suite completa de la API suma **84 pruebas aprobadas**, con una advertencia de deprecación de Starlette.

## FE-019: helpers del frontend

`uis/talent-pipeline-tracker/__tests__/candidate-api.test.ts` prueba paginación, detalle, notas y guardado mediante respuestas y red simuladas. El proyecto configura Jest con `next/jest` y no necesita iniciar el servidor frontend.

Desde la raíz del repositorio:

```bash
cd uis/talent-pipeline-tracker
npm install --package-lock=false
npm test -- --coverage --runInBand --coverageDirectory=/tmp/healthcore-fe019-coverage
```

Resultado: **13 pruebas aprobadas**; `lib/candidate-api.ts` alcanzó **73,17 %** de sentencias, **93,54 %** de ramas, **66,66 %** de funciones y **73,17 %** de líneas. Para comprobar tipos en un entorno nuevo, ejecutar `npx next typegen` y después `npx tsc --noEmit --incremental false`.

La instalación notificó vulnerabilidades en la versión de Next existente (`16.3.8`); su actualización requiere revisión independiente.

## Estrategia de aislamiento

- Usar tablas TinyDB aisladas en memoria para ejercitar persistencia real sin modificar datos locales. Preparar y limpiar usuarios, perfiles y tokens por prueba.
- Controlar el reloj y la configuración de expiración para probar los límites de forma determinista; no esperar tiempo real.
- Sustituir solo límites externos, como el envío de correo, y forzar fallos de almacenamiento específicos cuando sea necesario. Mantener reales el hash, la verificación y la lógica de tokens en los escenarios pertinentes.
- Verificar resultados, estado persistido, excepciones y códigos de negocio; no depender de detalles de serialización ni de respuestas HTTP completas.
- No escribir credenciales, tokens ni secretos reales en fixtures, logs o informes de cobertura.

## Hallazgos y flujo asistido por IA

La revisión asistida por IA sugirió probar el límite exacto de expiración persistida de un token de recuperación y su reutilización. Ambos casos están cubiertos por pruebas independientes.

La revisión también detectó un fallo real: un token de recuperación se aceptaba como credencial de acceso porque ambos comparten firma y la validación de acceso ignoraba el propósito. `decode_access_token` ahora rechaza tokens con propósito explícito; se mantiene la compatibilidad con los tokens de acceso actuales, que no incluyen ese campo. La batería verifica que un token de recuperación no autentique al usuario.

## Plan de casos

### Registro: `POST /users`, `create_user` y modelos de entrada

- **Camino feliz:** registrar correo y contraseña válidos con perfil opcional; se crea un usuario activo con rol `user`, contraseña hasheada y perfil vinculado, sin exponer el hash en el resultado.
- **Caso límite:** el correo con espacios o mayúsculas se normaliza; una variante del mismo correo se rechaza como duplicada con 409. Confirmar que un rol elevado solicitado no se concede y que el perfil puede tener campos opcionales nulos.
- **Modo de fallo:** contraseña vacía, correo inválido, nombre compuesto solo por espacios o campos extra se rechazan en el modelo; el servicio también rechaza contraseña ausente o vacía. Forzar un fallo al crear el perfil y verificar la eliminación compensatoria del usuario y perfil parcial.
- **Adicionales:** comprobar duplicados con `casefold`, entradas por diccionario y modelo, y que un fallo en la compensación no se interprete como registro exitoso. Investigar registros concurrentes con el mismo correo, ya que la comprobación e inserción no son atómicas.

### Inicio de sesión: `POST /auth/login` y `_authenticate`

- **Camino feliz:** usuario activo con contraseña correcta, también con variación de mayúsculas o espacios en el correo; se obtiene el usuario y se genera un token bearer cuyo sujeto corresponde a su ID.
- **Caso límite:** contraste entre contraseña vacía, espacios y diferencias de mayúsculas; el modelo rechaza la vacía, mientras que los espacios no se eliminan automáticamente.
- **Modo de fallo:** usuario inexistente, inactivo o contraseña incorrecta producen el mismo error 401 sin revelar cuál falló; el modelo rechaza correo inválido y campos extra.
- **Adicionales:** verificar comportamiento ante hash almacenado ausente o corrupto y ante contraseñas largas o multibyte en bcrypt; podrían producir excepciones en lugar de un fallo de autenticación controlado.

### Tokens de acceso: `security.py` y `get_current_user`

- **Camino feliz:** generar y validar un token firmado con `sub` válido, recuperar el usuario activo y respetar la duración configurada o explícita sin modificar los datos de entrada.
- **Caso límite:** comprobar el instante inmediatamente anterior, igual y posterior a `exp`, tanto en el decodificador como en la dependencia; documentar la semántica real de `python-jose` y contrastarla con el contrato esperado.
- **Modo de fallo:** token ausente, malformado, con firma o algoritmo incorrectos, expirado, sin `sub`, con `sub` no numérico o con usuario inexistente/inactivo debe rechazarse como credencial inválida.
- **Adicionales:** comprobar tokens sin `exp`, sujetos como números negativos y la ausencia de mutación del diccionario de entrada. Verificar que un token de recuperación no permita acceso a rutas protegidas; la corrección aplicada rechaza sus claims de propósito.

### Perfil autenticado: `GET /auth/me`, `GET /profiles/me`, `PUT /profiles/me`

- **Camino feliz:** obtener correo, rol y perfil del usuario autenticado sin devolver el hash; actualizar nombre, teléfono o dirección y recuperar los valores persistidos del mismo usuario.
- **Caso límite:** sin perfil vinculado, `/auth/me` devuelve perfil nulo mientras `/profiles/me` lo trata como inexistente. Probar actualización parcial, valores explícitamente nulos y nombre con espacios alrededor de contenido válido.
- **Modo de fallo:** usuario no autenticado rechazado por la dependencia; perfil inexistente produce 404; actualización vacía o con campos no permitidos produce 400 y nombre vacío o solo espacios produce 422.
- **Adicionales:** asegurar que nunca se modifica el perfil de otro usuario y distinguir campos omitidos de campos nulos explícitos.

### Solicitud de recuperación: `POST /auth/forgot-password`

- **Camino feliz:** cuenta activa existente genera un token y solicita el envío al correo registrado; se devuelve el mensaje genérico.
- **Caso límite:** cuenta inexistente o inactiva devuelve exactamente el mismo mensaje y no genera token ni envía correo; probar correo normalizado y una solicitud nueva que invalida el enlace anterior.
- **Modo de fallo:** ante `RuntimeError` del envío se invalida el token recién creado y se conserva la respuesta genérica; el modelo rechaza correo inválido o campos extra.
- **Adicionales:** probar fallo al generar o invalidar el token y excepciones de envío no convertidas en `RuntimeError`: podrían escapar y diferenciar cuentas existentes. Considerar diferencias de tiempo y ausencia de límites de solicitudes como riesgos potenciales, sin medirlos como pruebas HTTP.

### Tokens de recuperación: `password_reset_service.py`

- **Camino feliz:** crear un token para un usuario, guardar solo su resumen, consumirlo una vez y obtener el ID; una segunda utilización se rechaza.
- **Caso límite:** validar antes, exactamente en y después de la expiración persistida y del JWT; probar fechas persistidas sin zona horaria, reemplazo de un token previo e invalidación selectiva y por usuario sin afectar a otros.
- **Modo de fallo:** rechazar token malformado, firma incorrecta, expirado, reutilizado, sin registro, con propósito o `jti` incorrectos, sujeto inválido, usuario discordante o registro con fecha inválida.
- **Adicionales:** comprobar acceso concurrente al mismo token en un proceso y documentar que el bloqueo solo protege ese proceso; emisión e invalidación concurrentes y despliegues con varios procesos requieren especial atención. Verificar también el comportamiento ante claims requeridos ausentes, incluido `exp`.

### Restablecimiento: `POST /auth/reset-password`

- **Camino feliz:** token válido actualiza el hash, permite verificar la nueva contraseña, impide reutilizar el token e invalida otros enlaces pendientes del usuario.
- **Caso límite:** nueva contraseña vacía rechazada por el modelo; probar contraseña con espacios y contraseña igual a la anterior según el comportamiento actual.
- **Modo de fallo:** token inválido, vencido o ya usado, y usuario eliminado después de emitir el token, producen el mismo error 400; comprobar que no se modifica otra cuenta.
- **Adicionales:** forzar fallo al persistir el nuevo hash después del consumo: el token puede quedar gastado sin cambiar la contraseña. Comprobar qué ocurre si falla la invalidación posterior y si siguen funcionando tokens de acceso emitidos antes del cambio.

### Cambio de contraseña: `POST /auth/change-password` y `update_user_password`

- **Camino feliz:** usuario autenticado aporta su contraseña actual; se actualiza el hash y se invalidan sus enlaces de recuperación pendientes.
- **Caso límite:** contraseña nueva igual a la anterior o compuesta por espacios; documentar la política actual y el contraste con el mínimo de ocho caracteres exigido por las interfaces. El modelo rechaza cadenas vacías.
- **Modo de fallo:** contraseña actual incorrecta devuelve 400 sin alterar el hash ni los tokens; usuario ausente al actualizar devuelve 401; token de acceso inválido se rechaza por la dependencia.
- **Adicionales:** comprobar hash previo ausente o corrupto y fallo de persistencia o de invalidación. Los tokens de acceso existentes no se revocan al cambiar la contraseña.

### Correo y configuración: `mailer.py` y `config.py`

- **Camino feliz:** con configuración válida, construir un enlace de recuperación codificado y solicitar su envío al destinatario correcto, sustituyendo el transporte externo.
- **Caso límite:** URL con parámetros existentes y caracteres especiales en el token; duración de acceso positiva y duración de recuperación en los extremos 15 y 60 minutos.
- **Modo de fallo:** credenciales de correo ausentes, respuesta no satisfactoria o error de transporte producen `RuntimeError`; clave secreta ausente y duraciones fuera de rango impiden iniciar la configuración.
- **Adicionales:** probar duraciones no numéricas y confirmar que la clave, el token y la contraseña no aparezcan en logs de error.

### Utilidades compartidas TypeScript

- **Camino feliz:** `createAuthClient` registra e inicia sesión guardando el token; `createApiClient` lo adjunta solo a solicitudes protegidas; `createProfileClient` recupera y actualiza el perfil.
- **Caso límite:** ejecución sin `window`, sesión sin token, token vacío en la respuesta, URL base con o sin barra y validaciones de formulario de longitud y confirmación de contraseña.
- **Modo de fallo:** login 401, registro duplicado o inválido, registro exitoso con login posterior fallido y respuesta protegida 401 muestran o propagan el error previsto; se elimina la sesión cuando corresponde.
- **Adicionales:** comprobar que rutas externas no reciben el bearer, que no se redirige repetidamente desde login y que los formularios de recuperación y cambio de contraseña de ambas interfaces mantienen la misma política. Las validaciones integradas en componentes de interfaz quedan fuera de las pruebas unitarias de utilidades compartidas.