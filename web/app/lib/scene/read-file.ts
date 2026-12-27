// Downloads that survive a broken connection.

const TRIES = 4
const PAUSE_MS = 400

/**
 * Reads a file. A scene is some hundred megabytes in about eighty files, and a browser gives up every open request when the computer's
 * network changes (another Wi-Fi, a container that starts): what broke off is asked for again. An answer of the server is final.
 */
export async function readFile<T>(url: string, read: (response: Response) => Promise<T>, fetchFn: typeof fetch = fetch, headers?: Record<string, string>): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      const response = await fetchFn(url, { cache: 'no-cache', ...(headers && { headers }) })
      if (!response.ok) throw new Error(`${url.split('/').pop()}: ${response.status} ${response.statusText}`)
      return await read(response)
    } catch (cause) {
      if (!(cause instanceof TypeError) || attempt === TRIES) throw cause // fetch reports a broken connection as TypeError
      await new Promise((resolve) => setTimeout(resolve, PAUSE_MS * attempt))
    }
  }
}
