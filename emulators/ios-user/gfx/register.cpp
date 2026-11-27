// Glue into the iokit server. Built only into the main ios-user target (needs kern/iokit/registry.cpp).
#include "gfx.h"

namespace gfx {

void registerUserClients(std::shared_ptr<Gfx> g) {
    using kern::iokit::register_user_client;
    register_user_client("AppleCLCD", [g](const std::string&, uint32_t) { return makeClcdClient(g); });
    register_user_client("IOCoreSurfaceRoot", [g](const std::string&, uint32_t) { return makeCoreSurfaceClient(g); });
}

}  // namespace gfx
