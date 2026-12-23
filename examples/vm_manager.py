"""VM Manager — the Geometry OS hypervisor cockpit (Tier 3 KVM/QEMU control
plane, UI-first declaration over the receipted rung211-309 engine stack).

Boundary law: FlashX authors the cockpit tile; the hypervisor engine is the
host KVM/QEMU stack already receipted on this machine (adjudicated
2026-12-23 — engine claims verified verbatim against receipts):

  Engine (exists, receipted — NOT rebuilt here):
    - rung304 qemu_cmdline.txt: -enable-kvm x86_64 guest, virtio-blk/tablet/
      gpu, -display dbus,p2p=on,gl=on, QMP unix socket
    - dbus_tenant_surface.rs / dbus_atlas_mount.rs / dbus_input_bridge.rs:
      live guest display + input mounted as a GeOS tile
    - selection_kvm_paste.rs: 96-code printable-ASCII paste census
      (rung309 receipt, byte-exact vs live guest oracle)
    - qemu/qmp.rs: QMP control socket client

  Cockpit (this file): pages/buttons only. The api:vm.* endpoints are
  DECLARED here and wired by a glyph-lane pump rung (same UI-first
  precedent as glyph_studio's ASSEMBLE, declared pre-rung463, wired
  post-rung450). Clicking them before the pump route lands fails closed
  (no route in host table) — by design.

Pages:
  FLEET    — guest rows with BOOT (api:vm.boot): alpine-kvm (the receipted
             rung304 guest), riscv64 (qemu-system-riscv64), windows11.
  CONTROL  — PAUSE (api:vm.pause), SNAP (api:vm.snapshot), ISO (api:vm.iso)
             for the focused guest, plus RESET/RESUME below the row grid.
             Every grid widget sits at exactly a fleet-page footprint
             (shared geometry law → near-zero cross-page clear rects);
             RESET/RESUME add 2 fleet-page clear rects (well under cap).

Endpoint accounting (measured live via build().budget()): vm_manager has
NO app_slot, so scaffold contributes ZERO wm endpoints (those come from
app_slot children). Endpoints = vm.boot + vm.pause + vm.snapshot +
vm.iso + vm.reset + vm.resume = 6/8, with 2 slots reserved for the
pump-wiring rung's contract (e.g. api:vm.console focus). All vm.*
endpoints are DECLARED here and wired by a glyph-lane pump rung (same
UI-first precedent as glyph_studio's ASSEMBLE); clicking before the pump
route lands fails closed (no route in host table) — by design.

Guest framebuffer renders via dbus_tenant_surface (rung272/304) — NOT an
app_slot (app_slot mounts .rts.png glyph programs; guest pixels arrive on
the dbus surface). The viewport caption marks where that surface docks.

Budget (flashx_author check --json, authoritative): 2 pages, 26/60
widgets, 6/8 api endpoints, clear_rects_per_page [2, 0] (max 8).

Validate:  PYTHONPATH=src python3 -m flashx_author check examples/vm_manager.py --json
Compile:   PYTHONPATH=src FLASHX_GLYPH_REPO=<geometry_os_glyph> \
           python3 -m flashx_author build examples/vm_manager.py --out vm_manager.rts.png
"""
from flashx_author import Author

# era-safe palette (rung009 law: ranges, never brand hex)
C_RUN = (46, 139, 87)       # emerald — running / boot
C_HOLD = (140, 100, 40)     # amber — paused/snapshot states
C_ROW = (30, 60, 90)        # fleet row blue
C_VIEW = (60, 40, 90)       # viewport violet
C_TEXT = (210, 210, 210)

GUESTS = [("alpine-kvm", "receipted rung304 guest (x86_64, virtio, dbus)"),
          ("riscv64", "qemu-system-riscv64 target (TCG)"),
          ("windows11", "Tier 3 KVM guest (GUI/software via TCG or virt)")]


def build() -> Author:
    a = Author.scaffold(pages=["fleet", "control"])
    a.plan(["fleet", "control"])
    pages = {p.name: p for p in a.pages}

    # FLEET: three guest rows below the scaffold header, one BOOT endpoint
    # shared by all rows
    for i, (name, note) in enumerate(GUESTS):
        y = 48 + i * 46
        pages["fleet"].widget("txt", name, rect=(8, y, 120, 12), color=C_ROW)
        pages["fleet"].widget("txt", note, rect=(8, y + 14, 170, 10),
                              color=C_TEXT)
        pages["fleet"].widget("btn", "BOOT", action="api:vm.boot",
                              rect=(180, y, 52, 14), color=C_RUN)

    # CONTROL: every widget sits at EXACTLY a fleet-page footprint (shared
    # geometry law) so the fleet rows need zero clear rects. All endpoints
    # are declared-not-wired (pump rung pending); fail-closed until then.
    pages["control"].widget("txt", "focused: alpine-kvm",
                            rect=(8, 48, 120, 12), color=C_VIEW)
    pages["control"].widget(
        "txt", "guest framebuffer docks here via dbus_tenant_surface (rung272/304)",
        rect=(8, 62, 170, 10), color=C_TEXT)
    pages["control"].widget("btn", "PAUSE", action="api:vm.pause",
                            rect=(180, 48, 52, 14), color=C_HOLD)
    pages["control"].widget("txt", "state capture",
                            rect=(8, 94, 120, 12), color=C_VIEW)
    pages["control"].widget(
        "txt", "paste bridge live: 96 codes receipted (rung309)",
        rect=(8, 108, 170, 10), color=C_TEXT)
    pages["control"].widget("btn", "SNAP", action="api:vm.snapshot",
                            rect=(180, 94, 52, 14), color=C_HOLD)
    pages["control"].widget("txt", "iso mount",
                            rect=(8, 140, 120, 12), color=C_VIEW)
    pages["control"].widget(
        "txt", "virtio cdrom attach via QMP (qmp.rs media change)",
        rect=(8, 154, 170, 10), color=C_TEXT)
    pages["control"].widget("btn", "ISO", action="api:vm.iso",
                            rect=(180, 140, 52, 14), color=C_HOLD)

    # below the row grid: lifecycle pair on the 2 spare endpoint slots
    pages["control"].widget("btn", "RESET", action="api:vm.reset",
                            rect=(8, 166, 64, 14), color=C_HOLD)
    pages["control"].widget("btn", "RESUME", action="api:vm.resume",
                            rect=(80, 166, 64, 14), color=C_HOLD)
    return a
