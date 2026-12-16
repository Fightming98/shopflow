// 自动探测带有 ShopFlow 后端依赖的 Python 解释器并启动 E2E 专用后端。
// 可通过环境变量 SHOPFLOW_PYTHON 显式指定 Python 可执行文件路径。
import { spawn, spawnSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const e2eDir = path.dirname(fileURLToPath(import.meta.url))
const scriptPath = path.join(e2eDir, 'run_backend.py')
const REQUIRED_IMPORTS = 'import fastapi, sqlalchemy, alembic, uvicorn, jwt, pwdlib'

function pythonWorks(command, args = []) {
  const result = spawnSync(command, [...args, '-c', REQUIRED_IMPORTS], {
    encoding: 'utf8',
    timeout: 20000,
    windowsHide: true,
  })
  return result.status === 0
}

function findCondaShopflowPythons() {
  const results = []
  const condaCommand = process.env.CONDA_EXE || 'conda'
  try {
    const listResult =
      process.platform === 'win32'
        ? spawnSync(`${condaCommand} env list --json`, {
            encoding: 'utf8',
            timeout: 30000,
            shell: true,
            windowsHide: true,
          })
        : spawnSync(condaCommand, ['env', 'list', '--json'], {
            encoding: 'utf8',
            timeout: 30000,
            windowsHide: true,
          })
    if (listResult.status !== 0 || !listResult.stdout) return results
    const parsed = JSON.parse(listResult.stdout)
    for (const envPath of parsed.envs ?? []) {
      const base = path.basename(envPath).toLowerCase()
      if (base === 'shopflow') {
        const candidate =
          process.platform === 'win32'
            ? path.join(envPath, 'python.exe')
            : path.join(envPath, 'bin', 'python')
        results.push(candidate)
      }
    }
  } catch {
    // conda 不可用时继续尝试其他候选解释器
  }
  return results
}

function detectPython() {
  const candidates = []
  if (process.env.SHOPFLOW_PYTHON) candidates.push(process.env.SHOPFLOW_PYTHON)
  if (process.env.CONDA_PREFIX) {
    candidates.push(
      process.platform === 'win32'
        ? path.join(process.env.CONDA_PREFIX, 'python.exe')
        : path.join(process.env.CONDA_PREFIX, 'bin', 'python'),
    )
  }
  candidates.push(...findCondaShopflowPythons())
  candidates.push('python', 'python3')

  for (const candidate of candidates) {
    if (candidate && pythonWorks(candidate)) return candidate
  }
  return null
}

const pythonCommand = detectPython()
if (!pythonCommand) {
  console.error(
    '[e2e-backend] 未找到包含 FastAPI/SQLAlchemy/Alembic/PyJWT/pwdlib 依赖的 Python。\n' +
      '请先激活 shopflow Conda 环境（conda activate shopflow），或设置环境变量 SHOPFLOW_PYTHON 指向对应 python 可执行文件。',
  )
  process.exit(1)
}

console.log(`[e2e-backend] 使用 Python：${pythonCommand}`)
const child = spawn(pythonCommand, ['-u', scriptPath], {
  cwd: path.resolve(e2eDir, '../..'),
  stdio: 'inherit',
  env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
})

child.on('error', (error) => {
  console.error('[e2e-backend] 启动失败：', error)
  process.exit(1)
})

child.on('exit', (code) => {
  process.exit(code ?? 0)
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    if (!child.killed) child.kill()
  })
}
