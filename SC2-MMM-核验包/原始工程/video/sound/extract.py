from assets import *
import json,io
sys.path.append(r'D:\AI\工作室共用\运行环境\媒体检查\Lib\site-packages')
import soundfile as sf
wanted="""ambience_belshir emitter_junglebirdcall ui_victory_all
scv_gatherminerals scv_repair scv_wake scv_attacklaunch terran_constructionstart terran_constructionstage terran_constructionend commandcenter_upgradetoorbitalcommand
marine_attacklaunch marine_land marine_death_bodyfall_a marine_death_bodyfall_b marine_death_bodyfall_c marauder_attacklaunch marauder_explode marauder_bodyfall
medivac_death medivac_movement medivac_healstart medivac_healloop medivac_healend
terran_explosionlarge terran_explosionmedium terran_explosionsmall terran_multiplebulletattackimpact terran_singlebulletattackimpact
probe_gatherminerals probe_attacklaunch probe_attackimpact probe_death zealot_attacklaunch stalker_attacklaunch stalker_attackimpact stalker_explode_fall adept_attacklaunch adept_attackimpact adept_deathfx
protoss_buildingwarpstart protoss_buildingwarpfinish protoss_shieldimpact protoss_attackimpactmediumslice protoss_deathfx protoss_explosionlarge protoss_explosionsmall
mule_gatherminerals mule_explode missileturret_attacklaunch raven_autoturretattack siegetank_attacklaunch siegetank_morphtosiege siegetank_morphtotank siegetank_death siegetank_siegeattacklaunch siegetank_siegeattackimpact viking_assaultattacklaunch hellion_attacklaunch hellion_attackimpact
drone_mine drone_attacklaunch drone_attackimpact drone_death zergling_attacklaunch zergling_death queen_attack queen_attackimpactranged queen_death roach_attacklaunchranged roach_attackimpactranged roach_death broodling_attack broodling_death overlord_death zerg_buildingmorphstart zerg_buildingmorphend zerg_explosionlarge zerg_explosionsmall zerg_attackimpactsmallpiercing zerg_colonyinfestationloop""".split()
if __name__=='__main__':
    folder=base/'fx';folder.mkdir(exist_ok=True)
    files=entries();data={}
    with store() as store:
        for l in files:
            k=key(l)
            if k not in wanted or 'war3' in l:continue
            p=folder/Path(l).name
            if p.exists():continue
            try:
                blob=store.read(l)
                with sf.SoundFile(io.BytesIO(blob)) as f:
                    data[l]=[round(f.frames/f.samplerate,3),f.channels,f.samplerate]
                p.write_bytes(blob)
            except Exception as e:print(k,e)
    (base/'inventory.json').write_text(json.dumps(data,indent=1))
    print('count',len(data),'absent',set(wanted)-set(key(l) for l in folder.glob('*')))
    print([(k,data[v]) for k in wanted for v in [next((l for l in data if key(l)==k),None)] if v])
