-- CapeOS air link: 802.11 frames carried in Ethernet (EtherType 0x88B5) between a lab client and a lab AP.
-- CapeOS has no radio; its "air" is a cable. Each frame on it is a 4-octet shim, then one 802.11 frame with no
-- FCS (CapeOS lab contract, W-012 item 4):
--   octet 0     version   1
--   octet 1     band      0 = 2.4 GHz, 1 = 5 GHz, 2 = 6 GHz, 255 = any (probe requests only)
--   octets 2-3  length    of the 802.11 frame, big-endian
-- This dissector shows the shim, then hands the 802.11 frame to Wireshark's own 802.11 dissector, so a probe,
-- an authentication or an association reads exactly as it would in a Wi-Fi capture. EAPOL (the four-way
-- handshake) crosses the air as ordinary Ethernet and needs nothing from here.
local air = Proto("capeos_air", "CapeOS air link (802.11 in Ethernet)")
local bands = { [0] = "2.4 GHz", [1] = "5 GHz", [2] = "6 GHz", [255] = "any band" }
local f_version = ProtoField.uint8("capeos_air.version", "Version", base.DEC)
local f_band = ProtoField.uint8("capeos_air.band", "Band", base.DEC, bands)
local f_length = ProtoField.uint16("capeos_air.length", "802.11 frame length", base.DEC)
air.fields = { f_version, f_band, f_length }
local wlan = Dissector.get("wlan_withoutfcs")

function air.dissector(buf, pinfo, tree)
  if buf:len() < 4 then return 0 end
  local len = buf(2, 2):uint()
  local t = tree:add(air, buf(0, 4))
  t:add(f_version, buf(0, 1))
  t:add(f_band, buf(1, 1))
  t:add(f_length, buf(2, 2))
  t:append_text(", " .. (bands[buf(1, 1):uint()] or "unknown band"))
  if buf(0, 1):uint() ~= 1 or 4 + len > buf:len() then
    pinfo.cols.info = "CapeOS air frame (malformed)"
    return buf:len()
  end
  wlan:call(buf(4, len):tvb(), pinfo, tree)
  return 4 + len
end

DissectorTable.get("ethertype"):add(0x88B5, air)

-- CAPWAP control inside DTLS. The access point and the controller protect CAPWAP control (UDP 5246) with DTLS.
-- With the controller's key log, Wireshark decrypts it, but it doesn't know the decrypted bytes are CAPWAP:
-- this tells it, so a decrypted Join Request or Configuration Status reads as CAPWAP.
local capwap = Dissector.get("capwap")
if capwap then DissectorTable.get("dtls.port"):add(5246, capwap) end
