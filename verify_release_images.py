"""Offline app-only audit; no COM, ISP, keys or publishing."""
import hashlib,json,pathlib,collections
from nlp_agent import profile_bundle
from nlp_upload import to_image,load_hex
ROOT=pathlib.Path(__file__).resolve().parent
EXPECTED={'size_compact_peer_agent_8k': ('atmega328p', 28040, 974, 'f064450ee77ee7eadb7ab0e5df5f3e0fb2fa4447a6272f583518404e046fbef9'), 'pb_size_compact_peer_agent_8k': ('atmega328pb', 28388, 974, 'af67545d97e8d7998d0e926d312059a355c978e17d988ad808bf6f80e3acb574')}
def verify():
    out={}
    for profile,(mcu,flash,ram,digest) in EXPECTED.items():
        m,path=profile_bundle(profile)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest==m["hex_sha256"]
        assert m["mcu"]==mcu and m["flash"]==flash and m["static_sram"]==ram
        assert m["phy_bps"]==8000 and m["blink_ms"]==0 and m["flash_limit"]==28672 and m["static_sram_limit"]==1536
        assert m["peer_provision"]["default_armed"] is False
        seen=set();count=collections.Counter();eof=False
        for line in path.read_text(encoding="ascii").splitlines():
            assert not eof and line.startswith(":")
            b=bytes.fromhex(line[1:]);assert len(b)==b[0]+5 and not sum(b)&255
            n,a,k=b[0],int.from_bytes(b[1:3],"big"),b[3];count[k]+=1
            assert k in (0,1)
            if k==1:assert n==0 and a==0;eof=True
            else:
                assert n>0 and a+n<=0x7000
                for addr in range(a,a+n):assert addr not in seen;seen.add(addr)
        assert eof and count[1]==1 and min(seen)==0 and max(seen)==flash-1
        assert len(to_image(path))==flash and len(load_hex(path))==len(seen)
        out[profile]={"mcu":mcu,"hex_sha256":digest,"image_sha256":hashlib.sha256(to_image(path)).hexdigest(),
            "flash_bytes":flash,"flash_free_bytes":28672-flash,"static_sram_bytes":ram,"ram_remaining_bytes":2048-ram,
            "static_guard_margin_bytes":1536-ram,"record_counts":dict(count),"address_max":max(seen),
            "application_only":True,"boot_eeprom_lock_fuse_records":0,"signed_stage":False}
    assert len(list((ROOT/"firmware").rglob("*.hex")))==2
    return out
if __name__=="__main__":print(json.dumps(verify(),indent=2))
