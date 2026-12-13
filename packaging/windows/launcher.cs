// The double-click program. It starts the bundled Python without a console window.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;

[assembly: AssemblyTitle("Retail Measure")]
[assembly: AssemblyProduct("Retail Measure")]
[assembly: AssemblyVersion("@VERSION@.0")]

static class Launcher
{
    [DllImport("user32.dll")]
    static extern bool AllowSetForegroundWindow(int processId);

    [STAThread]
    static void Main(string[] args)
    {
        string folder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "app");
        string python = Path.Combine(folder, "pythonw.exe");
        if (!File.Exists(python))
        {
            // The usual cause is running the program from inside the zip.
            MessageBox.Show(
                "Please extract the whole zip file first, then open Retail Measure from the extracted folder.",
                "Retail Measure", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        // A file dropped on the icon is passed on. Windows paths cannot contain quotes.
        string arguments = "-B -m retail_measure.gui";
        if (args.Length > 0)
            arguments += " \"" + args[0] + "\"";

        var start = new ProcessStartInfo(python, arguments);
        start.UseShellExecute = false;
        try
        {
            Process process = Process.Start(start);
            AllowSetForegroundWindow(process.Id);
        }
        catch (Exception error)
        {
            MessageBox.Show("Retail Measure could not start.\n\n" + error.Message,
                "Retail Measure", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
