// The cloth worker (025 US3, research R5): steps the players' cloth off the page's thread (cloth-worker-host.ts).
import { workerHost } from './cloth-worker-host'
import type { FromWorker, ToWorker } from './cloth-worker-host'

const scope = self as unknown as { postMessage: (message: FromWorker, transfer: Transferable[]) => void, onmessage: ((event: MessageEvent<ToWorker>) => void) | null }
const handle = workerHost((message, transfer) => scope.postMessage(message, transfer))
scope.onmessage = (event) => handle(event.data)
