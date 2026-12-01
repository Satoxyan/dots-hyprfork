-- Quick Accent: tahan Alt kanan, tekan huruf/angka, pilih dengan panah,
-- lepas Alt kanan untuk mengetik karakter yang dipilih.
--
-- Hyprland tidak bisa membedakan Alt kiri/kanan di modmask, jadi Alt kanan
-- dipakai sebagai pemicu: press-nya masuk submap `quick-accent`, dan lepasnya
-- dideteksi lewat event keyboard (bind `release = true` di dalam submap tidak
-- jalan di Hyprland 0.57.2).

local qsAccent = "qs -c $qsConfig ipc call accent"
local keys = {
    "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M",
    "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
}

local function call(action)
    return hl.dsp.exec_cmd(qsAccent .. " " .. action)
end

hl.bind("Alt_R", function()
    hl.dispatch(hl.dsp.submap("quick-accent"))
    hl.dispatch(call("open"))
end, { ignore_mods = true, description = "Quick Accent: pick a character" })

hl.define_submap("quick-accent", function()
    for _, key in ipairs(keys) do
        local base = string.lower(key)
        hl.bind("ALT + " .. key, function()
            hl.dispatch(call("key " .. base .. " ''"))
        end)
        hl.bind("ALT + SHIFT + " .. key, function()
            hl.dispatch(call("key " .. base .. " 1"))
        end)
    end

    hl.bind("ALT + Left", call("prev"), { repeating = true })
    hl.bind("ALT + Right", call("next"), { repeating = true })
    hl.bind("ALT + Escape", function()
        hl.dispatch(call("cancel"))
        hl.dispatch(hl.dsp.submap("reset"))
    end)
end)

-- keycode 108 = KEY_RIGHTALT (evdev 100, Hyprland menambah 8).
hl.on("input.keyboard.key", function(code, _time, state)
    if code ~= 108 or state ~= 0 then
        return
    end
    hl.dispatch(call("commit"))
    hl.dispatch(hl.dsp.submap("reset"))
end)
