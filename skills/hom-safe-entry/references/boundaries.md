# Entry-point signatures in JS/TS

What to pattern-match at each stop. If the project wraps one of these in its own service, the origin is the wrapper's call into the underlying API — record the last hop, not the domain service above it. If this file disagrees with the code, trust the code.

## `http` — data arriving over the network

**Client side**

```ts
const body = await res.json();                    // fetch: Promise<any>
const { data } = await axios.get<Order[]>(url);   // the generic is a claim, not a check
this.http.get<Order[]>(url).subscribe(...)        // Angular HttpClient: same
const { data } = useQuery({ queryFn: ... })       // TanStack Query: origin is the queryFn's fetch
```

Also: `ky`, `ofetch`, `got`, GraphQL clients (Apollo, urql — `data` is typed by codegen, not checked), tRPC (checked only if the server's output validator runs), WebSocket `onmessage`, `EventSource`.

**Server side** — the request is the boundary: Express/Fastify/Koa `req.body`, `req.query`, `req.params`, `req.headers`; Next.js route handlers `await request.json()`, server actions' `FormData`; NestJS `@Body()`/`@Query()` (guarded only if a `ValidationPipe` actually runs for that route — check the module setup).

**Response-level gates count as guards.** Some HTTP wrappers take a predicate or validator that rejects a bad response before the callback runs (an `acceptance`/`validate`/`parse` option, an interceptor that checks shape). Read what it checks before grading `missing`. `validateStatus` checks the status, not the body.

## `subscription` — events and streams

- Node `EventEmitter.on(...)`, a DOM `CustomEvent`'s `detail`, `window.addEventListener('message', e => e.data)`, `BroadcastChannel`, Web Worker `onmessage`.
- An RxJS `Subject`/`BehaviorSubject`, a store (Redux, NgRx, Zustand, Pinia) **only if** something outside the app feeds it (an HTTP result, a socket, a storage read). Fed by in-app state → keep walking to whatever fills it.
- The annotation in a subscribe callback is a claim about what the emitter sends, not a check.

## `storage` — persisted reads

```ts
JSON.parse(localStorage.getItem(key) ?? 'null')   // corrupt data throws; a valid parse is any
await idb.get(store, key)                          // IndexedDB wrappers: any or unchecked T
await AsyncStorage.getItem(key)                    // React Native
cookies().get(name)?.value                         // string | undefined
await fs.readFile(path, 'utf8') → JSON.parse       // Node
await db.query(...) / ORM rows                     // typed by the ORM, unchecked against the live schema
```

Storage deserves extra suspicion in apps that keep data between versions (offline-first, PWAs, mobile): the blob was written by an **older version** of the app, so the shape correct at write time may not be the shape the code expects now.

## `param` — route, URL, CLI, environment

```ts
this.route.snapshot.paramMap.get('id')          // Angular: string | null
const { id } = useParams()                      // React Router: string | undefined
const sp = useSearchParams(); sp.get('tab')     // React Router / Next.js
params.id / searchParams.tab                    // Next.js page props
route.params.id / route.query.tab               // Vue Router: string | string[]
new URL(location.href).searchParams.get('x')
process.argv[2]; process.env.PORT
```

The recurring shape: `Number(param)` → `NaN` when absent, `0` when empty, and `-1`, `1.5`, `Infinity` pass `if (id)`. A truthiness check is not a validity check. Any `Number(...)`/`+x`/`parseInt` on a param with no `Number.isFinite` and range check after it is `missing` or `partial`. Note whether the read is a one-shot snapshot (stale if the route changes without re-creating the component) or a subscription.

## `internal-transform` — where the shape changes

Stop only where the shape genuinely changes: a DTO → model mapper, a payload builder folding several sources into one object, a normaliser that renames and retypes fields. A rename, a clone, a spread keeping the keys, or a `map` returning the same shape is a pass-through — keep walking upstream.

## `third-party` — boundaries you can't read into

Anything in `node_modules` whose behaviour you can't audit: native bridges (Capacitor, Cordova, React Native modules, Electron IPC from the main process), payment/maps/analytics SDKs, form builders, browser extensions' messages. Always graded `external`, never "probably fine". Native plugins especially return different shapes on iOS, Android and web; a guard tested on one platform's shape is `partial`.
