"""Run bundled helper programs through QProcess with cooperative cancellation."""

from qgis.PyQt.QtCore import QProcess, QProcessEnvironment


def run_helper(program, arguments, cancel_check, *, environment=None, merge_output=False, poll_ms=150):
    """Run a fixed helper without a shell and return its exit code and captured text.

    The argument list goes to the program unchanged, so file names are never parsed by a shell.
    cancel_check is called while the helper runs and may raise to stop it.
    """
    process = QProcess()
    if environment is not None:
        variables = QProcessEnvironment()
        for name, value in environment.items():
            variables.insert(str(name), str(value))
        process.setProcessEnvironment(variables)
    if merge_output:
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    else:
        process.setStandardOutputFile(QProcess.nullDevice())
    process.start(str(program), [str(argument) for argument in arguments])
    if not process.waitForStarted(30000):
        raise OSError(process.errorString())
    try:
        while not process.waitForFinished(poll_ms):
            if process.state() == QProcess.ProcessState.NotRunning:
                break
            cancel_check()
    finally:
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(10000)
    captured = process.readAllStandardOutput() if merge_output else process.readAllStandardError()
    text = bytes(captured).decode("utf-8", errors="replace").strip()
    code = process.exitCode() if process.exitStatus() == QProcess.ExitStatus.NormalExit else -1
    return code, text
