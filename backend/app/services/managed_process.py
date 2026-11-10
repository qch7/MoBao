"""兼容 Windows SelectorEventLoop 的可取消子进程执行。"""
import asyncio
import os
import signal
import subprocess

import anyio


async def stop_process_tree(process):
    try:
        if os.name == 'nt':
            if process.poll() is None:
                await asyncio.to_thread(
                    subprocess.run, ['taskkill', '/PID', str(process.pid), '/T', '/F'],
                    capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW,
                )
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    finally:
        if process.poll() is None:
            process.kill()
        await asyncio.to_thread(process.wait)


async def run_process(command, *, cwd, env, timeout, input_text=None):
    """返回 CompletedProcess。取消与超时都等待进程树退出及管道关闭。"""
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
    process = subprocess.Popen(
        command, cwd=str(cwd), env=env, shell=False,
        stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding='utf-8', errors='replace', **options,
    )
    reader = asyncio.create_task(asyncio.to_thread(process.communicate, input_text))
    try:
        output, _ = await asyncio.wait_for(asyncio.shield(reader), timeout=timeout)
    except BaseException as exc:
        with anyio.CancelScope(shield=True):
            try:
                await stop_process_tree(process)
            finally:
                output, _ = await asyncio.shield(reader)
        if isinstance(exc, asyncio.TimeoutError):
            raise subprocess.TimeoutExpired(command, timeout, output=output) from exc
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout=output)
