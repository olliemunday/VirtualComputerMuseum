// IOKit stand-in: an I/O Registry built from the device's flattened DeviceTree plus a few
// synthesized services, and the iokit MIG server (subsystem 2800) behind the io main port.
#pragma once
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "kern/ipc/ipc.h"

namespace kern {
class Kernel;
struct Task;
}

namespace kern::iokit {

// OSObject-like property values.
struct Value {
    enum Kind { Dict, Array, String, Data, Number, Bool } kind = String;
    std::vector<std::pair<std::string, std::shared_ptr<Value>>> dict;
    std::vector<std::shared_ptr<Value>> array;
    std::string str;            // String, or Data bytes
    uint64_t num = 0;
    int bits = 32;
    bool b = false;
    static std::shared_ptr<Value> s(const std::string& v) { auto x = std::make_shared<Value>(); x->kind = String; x->str = v; return x; }
    static std::shared_ptr<Value> d(const std::string& v) { auto x = std::make_shared<Value>(); x->kind = Data; x->str = v; return x; }
    static std::shared_ptr<Value> n(uint64_t v, int bits = 32) { auto x = std::make_shared<Value>(); x->kind = Number; x->num = v; x->bits = bits; return x; }
    static std::shared_ptr<Value> boolean(bool v) { auto x = std::make_shared<Value>(); x->kind = Bool; x->b = v; return x; }
    const Value* get(const std::string& k) const;
};
using ValueRef = std::shared_ptr<Value>;

std::string serialize_xml(const Value& v);        // OSSerialize XML (what IOCFUnserialize reads)
ValueRef parse_xml(const std::string& text);      // IOCFSerialize XML (matching dicts, set_properties)

struct Entry {
    std::string name;             // IOService plane name
    std::string dt_name;          // IODeviceTree plane name (empty: not in that plane)
    std::string location;
    std::vector<std::string> classes;   // most derived first
    Value props;                  // a Dict
    Entry* parent = nullptr;
    std::vector<std::unique_ptr<Entry>> children;
    ipc::PortRef port;            // kobject port (created on first use)
    uint64_t id = 0;
    std::string user_client;      // class of the user client opened by service_open_extended
    void set(const std::string& k, ValueRef v);
    bool conforms(const std::string& cls) const;
};

struct Iter;
struct Conn;

class Registry {
public:
    static std::unique_ptr<Registry> create(Kernel& k);
    explicit Registry(Kernel& k);
    ipc::PortRef main_port() const { return main_; }

    Entry* root() { return root_.get(); }
    Entry* lookup_path(const std::string& path);
    std::string path_of(Entry* e, const std::string& plane);
    std::vector<Entry*> match(const Value& matching);
    ipc::PortRef port_of(Entry* e);

    void handle(Task& sender, std::unique_ptr<ipc::Message> m, Entry* target, Iter* it, Conn* conn);
    // Adds the flattened DeviceTree (decrypted DeviceTree.bin payload) under the platform entry,
    // or a minimal synthesized tree when `path` is empty/unreadable. Then fills IODTNVRAM.
    void load_device_tree(const std::string& path);

private:
    void walk(Entry* e, std::vector<Entry*>& out);
    Kernel& k_;
    std::unique_ptr<Entry> root_;
    Entry* dt_root_ = nullptr;
    ipc::PortRef main_;
    uint64_t next_id_ = 0x100000100;
};

}  // namespace kern::iokit
