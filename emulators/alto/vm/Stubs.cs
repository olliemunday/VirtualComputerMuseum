// Browser stubs for desktop-only parts of ContraltoLib (names match the originals).
using Contralto.IO.Printing;

namespace Contralto.IO
{
    public class UDPEncapsulation : IPacketEncapsulation
    {
        public UDPEncapsulation(string name) { }
        public void RegisterReceiveCallback(ReceivePacketDelegate callback) { }
        public void Send(ushort[] packet, int length) { }
        public void Shutdown() { }
    }

    public class HostEthernetEncapsulation : IPacketEncapsulation
    {
        public HostEthernetEncapsulation(string name, byte hostAddress) { }
        public void RegisterReceiveCallback(ReceivePacketDelegate callback) { }
        public void Send(ushort[] packet, int length) { }
        public void Shutdown() { }
    }
}

namespace Contralto.IO.Printing
{
    public class PdfPageSink : IPageSink
    {
        public PdfPageSink(Configuration config) { }
        public void StartDoc() { }
        public void AddPage(byte[] rasters, int width, int height) { }
        public void EndDoc() { }
    }
}
