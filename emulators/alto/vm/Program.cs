using System.Runtime.InteropServices.JavaScript;
using Contralto;
using Contralto.Display;
using Contralto.IO;

// Entry point is empty; JS drives everything through AltoHost exports.
public static class Program { public static void Main() { } }

public class WebDisplay : IAltoDisplay
{
    public const int Width = 608, Height = 808, Stride = 76;
    public readonly byte[] Bits = new byte[Stride * Height];
    public bool FrameReady;

    static uint Stretch(ushort w)
    {
        uint s = 0;
        for (int j = 15; j >= 0; j--)
        {
            uint bit = (uint)(w >> j) & 1;
            s |= bit << (j * 2 + 1);
            s |= bit << (j * 2);
        }
        return s;
    }

    public void DrawDisplayWord(int scanline, int wordOffset, ushort word, bool lowRes)
    {
        if (lowRes)
        {
            int a = scanline * Stride + wordOffset * 4;
            uint s = Stretch(word);
            Bits[a] = (byte)(s >> 24); Bits[a + 1] = (byte)(s >> 16);
            Bits[a + 2] = (byte)(s >> 8); Bits[a + 3] = (byte)s;
        }
        else
        {
            int a = scanline * Stride + wordOffset * 2;
            Bits[a] = (byte)(word >> 8); Bits[a + 1] = (byte)word;
        }
    }

    public void DrawCursorWord(int scanline, int xOffset, bool whiteOnBlack, ushort cursorWord)
    {
        int a = scanline * Stride + xOffset / 8;
        uint d = (uint)((Bits[a] << 24) | (Bits[a + 1] << 16) | (Bits[a + 2] << 8) | Bits[a + 3]);
        uint c = (uint)(cursorWord << (16 - (xOffset % 8)));
        d = whiteOnBlack ? (d | c) : (d & ~c);
        Bits[a] = (byte)(d >> 24); Bits[a + 1] = (byte)(d >> 16);
        Bits[a + 2] = (byte)(d >> 8); Bits[a + 3] = (byte)d;
    }

    public void Render() { FrameReady = true; }
}

public static partial class AltoHost
{
    static AltoSystem? _sys;
    static WebDisplay _disp = new();

    [JSExport]
    public static void WriteFile(string path, byte[] data)
    {
        var dir = Path.GetDirectoryName(path);
        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
        File.WriteAllBytes(path, data);
    }

    [JSExport]
    public static byte[] ReadFile(string path) => File.ReadAllBytes(path);

    // Start system. drive0/drive1 are VFS paths ("" for none). systemType: 0=AltoI(1K),1=AltoI(2K)... see SystemType enum.
    [JSExport]
    public static string Start(string drive0, string drive1, string systemType)
    {
        try
        {
            var cfg = new Configuration();
            cfg.SystemType = Enum.Parse<SystemType>(systemType, true);
            cfg.Drive0Image = string.IsNullOrEmpty(drive0) ? null : drive0;
            cfg.Drive1Image = string.IsNullOrEmpty(drive1) ? null : drive1;
            cfg.ThrottleSpeed = false;
            cfg.EnablePrinting = false;
            _sys = new AltoSystem(cfg);
            _sys.AttachDisplay(_disp);
            return "ok";
        }
        catch (Exception e) { return e.ToString(); }
    }

    // Run until a frame renders or maxSteps reached. Returns steps executed, or -1 on error.
    [JSExport]
    public static int RunFrame(int maxSteps)
    {
        if (_sys == null) return -1;
        _disp.FrameReady = false;
        int n = 0;
        try
        {
            while (n < maxSteps && !_disp.FrameReady) { _sys.SingleStep(); n++; }
        }
        catch (Exception e) { LastError = e.ToString(); return -1; }
        return n;
    }

    public static string LastError = "";
    [JSExport] public static string GetLastError() => LastError;
    [JSExport] public static bool FrameReady() => _disp.FrameReady;
    [JSExport] public static byte[] GetFrame() => _disp.Bits;

    [JSExport] public static void Reset() => _sys?.Reset();
    [JSExport] public static void KeyDown(int key) => _sys?.Keyboard.KeyDown((AltoKey)key);
    [JSExport] public static void KeyUp(int key) => _sys?.Keyboard.KeyUp((AltoKey)key);
    [JSExport] public static void KeysetDown(int k) => _sys?.MouseAndKeyset.KeysetDown((AltoKeysetKey)k);
    [JSExport] public static void KeysetUp(int k) => _sys?.MouseAndKeyset.KeysetUp((AltoKeysetKey)k);
    [JSExport] public static void MouseMove(int dx, int dy) => _sys?.MouseAndKeyset.MouseMove(dx, dy);
    [JSExport] public static void MouseMoveAbs(int x, int y) => _sys?.MouseAndKeyset.MouseMoveAbsolute(x, y);
    [JSExport] public static void MouseDown(int b) => _sys?.MouseAndKeyset.MouseDown((AltoMouseButton)b);
    [JSExport] public static void MouseUp(int b) => _sys?.MouseAndKeyset.MouseUp((AltoMouseButton)b);
}
