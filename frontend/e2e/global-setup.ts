import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { dataDir } from './env'

/**
 * Each run gets a unique disposable data directory. Old run directories are
 * pruned, but only inside frontend/e2e/.tmp (never the real learner data).
 */
export default async function globalSetup() {
  const resolved = path.resolve(dataDir)
  const realData = path.resolve(process.cwd(), '..', 'data')
  const allowedRoot = path.resolve(process.cwd(), 'e2e')
  const allowed = resolved.startsWith(allowedRoot + path.sep) || resolved.startsWith(path.resolve(os.tmpdir()) + path.sep)
  if (resolved === realData || !allowed) {
    throw new Error(`Refusing to use unsafe E2E data dir: ${resolved}`)
  }
  const parent = path.dirname(resolved)
  fs.mkdirSync(parent, { recursive: true })
  for (const entry of fs.readdirSync(parent)) {
    const candidate = path.join(parent, entry)
    if (candidate !== resolved && entry.startsWith('run-')) {
      fs.rmSync(candidate, { recursive: true, force: true })
    }
  }
  // The web server may already be running against this directory, so never
  // delete the active one. Each run gets a unique directory instead.
  fs.mkdirSync(resolved, { recursive: true })
  console.log(`E2E data directory: ${resolved}`)
}
