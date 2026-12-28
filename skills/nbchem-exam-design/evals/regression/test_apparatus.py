"""实验线稿的端口、数据、分版、分组、错图拦截和批量渲染。"""
from pathlib import Path
import json
import io
import sys
from xml.etree import ElementTree as ET
import contextlib
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import draw, stamp
from nbdraw import apparatus as A, labcatalog as L, guard, labglass
from nbdraw.labpen import Pen, smooth
from nbdraw.common import Canvas, plt
from nbflow import figures


class Lab(unittest.TestCase):
    def setUp(self):
        guard.ISSUES.clear()
        guard.NOTES.clear()
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.addCleanup(plt.close,"all")
        self.addCleanup(guard.ISSUES.clear)
        self.addCleanup(guard.NOTES.clear)

    def pic(self,**spec):
        return draw.render(dict(type="apparatus",**spec),str(self.dir/'图.svg'))

    def _seal_view(self, items, box, tubes=None):
        """固定物理坐标，直接比较塞面墨迹。画布自动裁边不影响比较。"""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from copy import deepcopy
        with patch.object(A.LabCanvas, "save", return_value=(1,1)):
            result = self.pic(items=deepcopy(items), tubes=deepcopy(tubes or []))
        self.assertFalse(result[2])
        cv = Canvas.LAST
        x,y,w,h = box
        cv.ax.set_xlim(x,x+w)
        cv.ax.set_ylim(y,y+h)
        cv.fig.set_size_inches(w/72,h/72)
        cv.fig.set_dpi(720)
        for artist in cv.ax.get_children():
            artist.set_snap(False)
        canvas = FigureCanvasAgg(cv.fig)
        canvas.draw()
        img = np.asarray(canvas.buffer_rgba())[:,:,0].copy()
        plt.close(cv.fig)
        return img

    def test_stopper_long_short_opaque(self):
        for n in (1,2,3,4):
            with self.subTest(holes=n):
                def view(tube):
                    ts = {f"t{i}": ("long" if i%2==0 else "short") if tube else "hole" for i in range(n)}
                    return self._seal_view([dict(kind="gas_bottle",tubes=ts,nw=12)],(-10,46,20,18))
                plain,piped = view(False),view(True)
                np.testing.assert_array_equal(piped[60:140],plain[60:140])
                self.assertGreater(np.sum(plain[60:140]<128),1000)
                for band in (slice(0,50),slice(150,180)):
                    self.assertGreater(np.sum(piped[band]!=plain[band]),100)

    def test_stopper_into_after_assembly(self):
        items=[dict(kind="gas_bottle",id="a",x=0),dict(kind="gas_bottle",id="b",x=80,tubes={"in":"hole"})]
        tubes=[{"from":"a.out","to":"b.in","into":21,"h":81}]
        area=(73,44,14,20)
        plain=self._seal_view(items,area)
        piped=self._seal_view(items,area,tubes)
        np.testing.assert_array_equal(piped[60:140],plain[60:140])
        self.assertGreater(np.sum(plain[160:]!=piped[160:]),100)
        self.assertFalse(self.pic(items=items,tubes=tubes,notes=[dict(at=[75,43],to=[-16,-10],text="甲")])[2])
        names=[g.get('data-name') for g in ET.parse(self.dir/'图.svg').findall('.//{*}g[@data-name]')]
        mask=names.index('b · gas_bottle · 橡皮塞')
        self.assertLess(names.index('导管 1'),mask)
        self.assertLess(mask,names.index('引线 1'))

    def test_stopper_thermometer_on_flask(self):
        items=[dict(id='f',kind='round_flask',stopper=True)]
        box=(-5,63,10,19)
        plain=self._seal_view(items,box)
        inserted=self._seal_view(items+[dict(kind="thermometer",on="f.top",joint=False)],box)
        np.testing.assert_array_equal(plain[80:150],inserted[80:150])
        self.assertGreater(np.sum(plain[:50]!=inserted[:50]),120)
        self.assertGreater(np.sum(plain[165:]!=inserted[165:]),100)

    def test_stopper_tilted_test_tube(self):
        for angle in (0,38,97,-32):
            with self.subTest(angle=angle):
                theta=np.deg2rad(angle)
                x,y=67*np.sin(theta),67*np.cos(theta)
                def draw_tube(slot):
                    return self._seal_view([dict(kind="test_tube",angle=angle,tubes={"in":slot})],(x-2,y-2,4,4))
                plain=draw_tube("hole")
                self.assertGreater(np.sum(plain<128),60)
                np.testing.assert_array_equal(plain,draw_tube("short"))

    def test_stopper_horizontal_tube(self):
        for s in (-1,1):
            # 管轴上下 1.5 磅处原来有贯穿整个塞面的两条管壁。
            im=self._seal_view([dict(kind="hard_tube",x=0,y=0)],(s*46.5-3,4.5,6,6))
            self.assertGreater(np.sum(im<150),200)
            self.assertLess(np.max(np.mean(im<150,axis=1)),.55)

    def test_stopper_unused_hole_is_visible(self):
        def view(n,tubes=None):
            return self._seal_view([dict(kind="plug",holes=n,id="p")],(-10,-2,20,9),tubes)
        solid=view(0)
        for n in (1,2,3):
            with self.subTest(n=n):
                unused=view(n)
                first=round((10-(n-1)*11*.32)*10)
                occupied=view(n,[{"from":"p.hole1","open":"right"}])
                self.assertGreater(np.sum(unused!=solid),300)
                np.testing.assert_array_equal(occupied[:,first-15:first+15],solid[:,first-15:first+15])
                np.testing.assert_array_equal(occupied[:,first+30:],unused[:,first+30:])

    def test_stopper_opt_out(self):
        def view(stopper):
            return self._seal_view([dict(kind="gas_bottle",stopper=stopper,tubes={"in":"long"})],(-.7,54.2,1.4,3))
        self.assertTrue(np.all(view(False)==255))
        self.assertGreater(np.sum(view(True)<150),30)

    def test_stopper_aliases(self):
        for a,b in [("橡皮塞","实心塞"),("单孔橡皮塞","单孔塞"),("双孔橡皮塞","双孔塞"),("三孔橡皮塞","三孔塞")]:
            self.assertEqual(L.preset(a),L.preset(b))
            self.assertTrue(any(b in entry for entry in L.lookup(a)))

    def test_only_one_meniscus(self):
        from nbdraw.labmeasure import meniscus
        for kind, height in (("凹", 10), ("凸", 4), ("平", 7)):
            cv = Canvas()
            meniscus(Pen(cv), 13, 7, 3, kind)
            self.assertEqual(len(cv.ax.lines)+len(cv.ax.patches),1)
            if kind == "平":
                np.testing.assert_allclose(cv.ax.lines[0].get_ydata(), [7,7])
            else:
                v = cv.ax.patches[0].get_path().vertices
                np.testing.assert_allclose(v[[0,3,6]], [[-13,height],[0,7],[13,height]])
                np.testing.assert_allclose(v[2:5,1],7)

    def test_titration_pair_on_scale(self):
        from nbdraw.labmeasure import reading
        for value, start in ((.48,0), (20.16,19)):
            cv = Canvas()
            ports,_ = reading(cv,dict(reading=value,guide=True),10,12)
            level = 12+113-103*(value-start)/2
            self.assertAlmostEqual(ports["surface"][0][1],level)
            self.assertGreater(ports["low"][0][1],ports["high"][0][1])
            arcs = [a.get_path().vertices for a in cv.ax.patches if a.get_linewidth() > 0 and len(a.get_path().vertices) == 7]
            self.assertEqual(len(arcs), 1)
            self.assertAlmostEqual(arcs[0][3,1],level)
            for part in cv.ax.lines[-2:]:
                np.testing.assert_allclose(part.get_ydata(),level)
                self.assertNotEqual(np.sign(part.get_xdata()[0]-10),0)
                self.assertGreater(np.prod(part.get_xdata()-10),0)

    def test_tube_outer_margin(self):
        from nbdraw.labpen import draw_tube
        cv=Canvas()
        draw_tube(cv,[(0,0),(0,10),(15,10)],w=6)
        self.assertLessEqual(cv.b[0],-3)
        self.assertGreaterEqual(cv.b[3],13)

    def test_boat_visible_powder(self):
        from nbdraw.labtrain import boat
        cv=Canvas()
        boat(cv,{},0,0)
        self.assertGreater(cv.b[3],9)
        self.assertLessEqual(cv.b[3],10)
        for w in (3.8,0,True,float("nan"),float("inf")):
            with self.assertRaisesRegex(ValueError,"瓷舟"):
                boat(cv,{"W":w},0,0)

    def test_pipette_capacity_rotates_with_glass(self):
        from nbdraw.labparts import pipette
        cv=Canvas()
        with patch.object(cv,"text",wraps=cv.text) as emit:
            pipette(cv,dict(angle=-90,mL=25),8,10)
        np.testing.assert_allclose(emit.call_args.args[:2],(62,10))
        self.assertEqual(emit.call_args.args[2],"25 mL")
        self.assertEqual(emit.call_args.kwargs["rotation"],0)

    def test_parts_share_svg_stacking_order(self):
        from nbdraw import labsvg
        cv=Canvas()
        cv.groups={}
        before=set(cv.ax.get_children())
        top,=cv.ax.plot([0,5],[0,3],zorder=7)
        bottom,=cv.ax.plot([0,5],[0,3],zorder=1)
        labsvg.tag(cv,before,"下磨口")
        before=set(cv.ax.get_children())
        overlay,=cv.ax.plot([1,6],[1,4],zorder=.2)
        labsvg.tag(cv,before,"上磨口")
        self.assertLess(bottom.get_zorder(),top.get_zorder())
        self.assertLess(top.get_zorder(),overlay.get_zorder())

    def test_coil_open_tangent(self):
        cv=Canvas()
        labglass.condenser(cv,dict(style="coil",turns=6),0,0)
        walls=[a for a in cv.ax.patches if abs(a.get_linewidth()-2.34)<.01 or abs(a.get_linewidth()-1.22)<.01]
        self.assertEqual(len(walls),2)
        np.testing.assert_allclose(walls[0].get_path().vertices,walls[1].get_path().vertices)
        for wall in walls:
            self.assertEqual(wall.get_capstyle(),"butt")
            v=wall.get_path().vertices
            self.assertEqual(len(v),1+13*3)
            for i in range(3,len(v)-1,3):
                np.testing.assert_allclose(v[i-1:i+2,0],v[i,0])
                self.assertLess(v[i-1,1],v[i,1])
                self.assertLess(v[i,1],v[i+1,1])

    def test_single(self):
        for title in ("球形冷凝管","三口烧瓶","恒压漏斗","锥形瓶","长颈漏斗"):
            self.assertFalse(self.pic(仪器=title)[2])

    def test_identifier(self):
        with self.assertRaisesRegex(ValueError,"重复"):
            self.pic(items=[dict(id="b",kind="烧杯")]*2)

    def test_reserved(self):
        with self.assertRaisesRegex(ValueError,"重复占用"):
            self.pic(items=[dict(kind="洗气瓶"),dict(kind="洗气瓶")],tubes=[["a.out","b.in"],["a.out","b.out"]])

    def test_unknown_port(self):
        with self.assertRaisesRegex(ValueError,"找不到端口"):
            self.pic(items=[dict(kind="洗气瓶")],tubes=[["a.bad","a.out"]])

    def test_missing_apparatus(self):
        with self.assertRaisesRegex(ValueError,"非空"): self.pic(items=[])

    def test_fill(self):
        with self.assertRaisesRegex(ValueError,"液面"): self.pic(仪器="烧杯",参数=dict(liquid=3))

    def test_wrong_structure(self):
        with self.assertRaisesRegex(ValueError,"冷凝管"): self.pic(items=[dict(kind="condenser",style="bad")])

    def test_bulbs_guard(self):
        with self.assertRaisesRegex(ValueError,"球泡"): self.pic(仪器="球形冷凝管",参数=dict(bulbs=0))

    def test_bulb_pitch(self):
        with self.assertRaisesRegex(ValueError,"过短"): self.pic(仪器="球形冷凝管",参数=dict(bulbs=11,L=60))

    def test_open_bulbs(self):
        for n in (3,4,6):
            cv=Canvas()
            labglass.condenser(cv,guard.Spec(dict(style="ball",bulbs=n,water=False)),0,0)
            from matplotlib.path import Path as P
            continuous=[p for p in cv.ax.patches if p.get_path().codes is not None and
                        int((p.get_path().codes==P.CURVE4).sum())==6*n]
            self.assertEqual(len(continuous),2)

    def test_rotated_inlets(self):
        for a in [-65,-20,0,20,55,90,123,182,270]:
            for s in (1,-1):
                cv=Canvas()
                ports,_=A.condenser(cv,guard.Spec(dict(angle=a,water_side=s)),11,26)
                self.assertLess(ports["water_in"][0][1],ports["water_out"][0][1])
                plt.close(cv.fig)

    def test_water_diff(self):
        self.assertTrue(self.pic(仪器="球形冷凝管",参数=dict(angle=0,same_side=True,water=True))[2])

    def test_column_turns(self):
        self.assertFalse(self.pic(仪器="蛇形冷凝管",参数=dict(turns=7,angle=80))[2])

    def test_wrong_side(self):
        with self.assertRaisesRegex(ValueError,"water_side"): self.pic(仪器="球形冷凝管",参数=dict(water_side=2))

    def test_feed(self):
        self.assertTrue(self.pic(items=[dict(kind="洗气瓶"),dict(kind="洗气瓶")],tubes=[["a.in","b.out"]])[2])

    def test_low_liquid(self):
        self.assertTrue(self.pic(仪器="洗气瓶",参数=dict(liquid=.02))[2])

    def test_inverted(self):
        ports,_=A.beaker(Canvas(),guard.Spec(dict(funnel=True,liquid=.4)),0,0)
        self.assertLess(abs(ports["rim"][0][1]-ports["surface"][0][1]),.1)

    def test_sunk(self):
        self.assertTrue(self.pic(仪器="倒置漏斗吸收",参数=dict(depth=5))[2])

    def test_bad_zone(self):
        with self.assertRaisesRegex(ValueError,"温区"): self.pic(成套="管式炉",温区=4)

    def test_bad_crucible(self):
        with self.assertRaisesRegex(ValueError,"瓷舟"): self.pic(成套="管式炉",舟位=3)

    def test_zone_names(self):
        with self.assertRaisesRegex(ValueError,"zone_labels"): self.pic(成套="管式炉",区名=["Ⅰ"])

    def test_assembly(self):
        dim,info,issues,_=self.pic(成套="双温区管式炉",样品="样品",洗气液="洗气液",液体="液体",固体="固体",通入="N2",吸收液="水",show_ports=True)
        self.assertFalse(issues)
        self.assertLess(dim[0],14.6)
        self.assertIn("zone2"," ".join(info))
        self.assertIn("branch"," ".join(info))

    def test_zone_variants(self):
        for n in (1,2,3):
            for k in range(1,n+1):
                self.assertFalse(self.pic(成套="管式炉",温区=n,舟位=k,样品="样品")[2])

    def test_assembly_dims(self):
        data=L.preset("双温区管式炉")
        a=draw.render(data,str(self.dir/'a.png'))[0]
        b=draw.render(dict(data,标药品=False),str(self.dir/'b.png'))[0]
        self.assertTrue(np.allclose(a,b))

    def test_no_silent_miss(self):
        self.assertIn("bulbz"," ".join(self.pic(仪器="球形冷凝管",参数=dict(bulbz=5))[2]))

    def test_sleeve(self):
        with self.assertRaisesRegex(ValueError,"套管"):
            self.pic(items=[dict(kind="洗气瓶"),dict(kind="洗气瓶")],tubes=[{"from":"a.out","to":"b.in","sleeve":[[1,.9,80]]}])

    def test_smooth(self):
        p,c=smooth([(0,0),(0,0),(0,3),(2,3)],5)
        self.assertTrue(np.isfinite(p).all())
        self.assertEqual(len(c),5)

    def test_conflicting_route(self):
        with self.assertRaisesRegex(ValueError,"via"):
            self.pic(items=[dict(kind="洗气瓶"),dict(kind="洗气瓶")],tubes=[{"from":"a.out","to":"b.in","via":[[0,110]],"h":78}])

    def test_curve_svg(self):
        self.pic(成套="管式炉",温区=2)
        root=ET.parse(self.dir/'图.svg')
        self.assertFalse(root.findall(".//{*}image"))
        ids=[x.get("id") for x in root.findall(".//*[@id]")]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertGreaterEqual(len(root.findall(".//{*}g[@data-name]")),16)
        self.assertGreater(len(root.findall(".//{*}clipPath")),5)

    def test_dual(self):
        raw=dict(type="apparatus",成套="管式炉",样品={"学生版":"①","教师版":"滤渣"})
        import hashlib
        answer=self.dir/'图.json'
        answer.write_text(json.dumps(raw),encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()): ok,report=figures._one(str(answer),raw,None)
        self.assertTrue(ok,report)
        sta,tea=(self.dir/'图.png',self.dir/'图-答案.png')
        self.assertEqual(stamp.read(sta)["版本"],"学生版")
        self.assertEqual(stamp.read(tea)["版本"],"教师版")
        self.assertNotEqual(stamp.image_key(sta.read_bytes()),stamp.image_key(tea.read_bytes()))
        self.assertNotIn("滤渣",str(stamp.read(sta)))
        self.assertNotIn("滤渣",sta.with_suffix('.svg').read_text(encoding='utf-8'))
        T=type("X",(),dict(path=lambda _,name:self.dir/name))
        self.assertTrue(figures.fresh(T(),'图.json',raw))
        sta.with_suffix('.svg').write_bytes(b"<svg/>")
        self.assertFalse(figures.fresh(T(),'图.json',raw))
        with contextlib.redirect_stdout(io.StringIO()): ok,_=figures._one(str(answer),raw,None)
        self.assertTrue(ok)
        self.assertEqual((self.dir/'图.另存.svg').read_bytes(),b"<svg/>")

    def test_draft(self):
        bad=dict(type="apparatus",仪器="倒置漏斗吸收",参数=dict(depth=7))
        with contextlib.redirect_stdout(io.StringIO()): code=draw.make(bad,str(self.dir/"q.png"))
        self.assertEqual(code,2)
        self.assertTrue((self.dir/"q.待改.png").is_file())
        self.assertFalse((self.dir/"q.png").is_file())

    def test_search(self):
        self.assertEqual(len(L.lookup()),len(L.CATALOG))
        self.assertIn("球形冷凝管",L.lookup("球型冷凝管")[0])

    def test_all(self):
        for name in L.CATALOG:
            with self.subTest(name=name):
                guard.ISSUES.clear()
                spec=L.preset(name)
                self.assertFalse(draw.render(spec,str(self.dir/"item.svg"))[2])
                self.assertFalse(ET.parse(self.dir/"item.svg").findall(".//{*}image"))

    def test_legacy(self):
        for j in range(1,8):
            d=json.loads((ROOT/f"assets/draw-examples/apparatus-{j}.json").read_text(encoding="utf-8"))
            self.assertFalse(draw.render(d,str(self.dir/"item.png"))[2])

    def test_no_overwrite(self):
        path=self.dir/'保留.json'
        path.write_bytes(b'keep')
        with patch.object(sys,'argv',['draw.py','--new','冷凝管','-o',str(path)]):
            with self.assertRaises(SystemExit): draw.main()
        self.assertEqual(path.read_bytes(),b'keep')


    def test_catalog_counts_and_template_identity(self):
        groups={g for g,_ in L.CATALOG.values()}
        self.assertEqual(len(groups),13)
        self.assertEqual(sum(g=="成套装置" for g,_ in L.CATALOG.values()),18)
        specs=[json.dumps(L.preset(name),sort_keys=True) for name in L.CATALOG]
        self.assertEqual(len(specs),171)
        self.assertEqual(len(set(specs)),171)
        self.assertEqual(set(L.INDEX.values()),set(L.CATALOG))
        for code,name in L.INDEX.items():
            self.assertEqual(L.preset(code),L.preset(name))

    def test_alias_search(self):
        self.assertEqual(L.preset("a10"),L.preset("球形冷凝管"))
        self.assertEqual(L.preset("ph计"),L.preset("台式pH计"))
        self.assertEqual(L.preset("S08")["成套"],"双温区管式炉")
        self.assertGreaterEqual(len(L.lookup("冷凝管")),4)
        self.assertEqual(len(L.lookup("成套装置")),18)

    def test_catalog_reuse(self):
        data=L.preset("薄层色谱板")
        data["items"][0]["spots"][0][0]=.54
        self.assertNotEqual(data,L.preset("薄层色谱板"))

    def test_set_not_part(self):
        with self.assertRaisesRegex(ValueError,"成套"):
            self.pic(仪器="柱层析")

    def test_comparison(self):
        raw=L.preset("仪器对照")
        for teacher in (False,True):
            v=draw.versions(raw,teacher)[0]
            spec=A.expand(guard.wrap(v))
            self.assertEqual(len(spec["items"]),4)
            self.assertEqual([it["label"] for it in spec["items"]],list("ABCD"))
            self.assertEqual(["content" in it for it in spec["items"]],[teacher]*4)
            pos=[(it["x"],it["y"]) for it in spec["items"]]
            if teacher:self.assertEqual(old,pos)
            old=pos
            self.assertFalse(draw.render(v,str(self.dir/"dual.svg"))[2])

    def test_long_comparison(self):
        self.assertFalse(self.pic(对照=["锥形瓶","碘量瓶","排水集气","干燥器","三阀吸球","气体注射器"],
                                  编号="甲乙丙丁戊己",标名称=True)[2])

    def test_bad_comparison(self):
        for val in (["试管"],["试管"]*7,["试管","分液"],["试管","仪器对照"]):
            with self.subTest(val=val),self.assertRaisesRegex(ValueError,"对照"):
                self.pic(对照=val)

    def test_mismatched_number_count(self):
        with self.assertRaisesRegex(ValueError,"编号"):self.pic(对照=["试管","洗气瓶"],编号="ABC")
        with self.assertRaisesRegex(ValueError,"编号"):self.pic(成套="制气",固体="试样",净化=["水"],编号="甲")

    def test_no_caption_comparison(self):
        self.assertFalse(self.pic(对照=["试管","漏斗架"],编号=False,标名称=False)[2])

    def test_single_ph(self):
        v=L.preset("测定pH")
        self.assertFalse(draw.render(v,str(self.dir/'ph.svg'))[2])
        v["示值"]=""
        self.assertFalse(draw.render(v,str(self.dir/'blank.svg'))[2])
        self.assertNotEqual((self.dir/'ph.svg').stat().st_size,(self.dir/'blank.svg').stat().st_size)

    def test_bad_ph(self):
        with self.assertRaisesRegex(ValueError,"示值"):
            self.pic(成套="测定pH",示值="nan")

    def test_titration_pairs(self):
        self.assertFalse(self.pic(成套="滴定前后读数",初读数=0,终读数=25,辅助线=True)[2])
        with self.assertRaisesRegex(ValueError,"终读数"):
            self.pic(成套="滴定前后读数",初读数=18.2,终读数=2.3)

    def test_scales(self):
        from nbdraw.labmeasure import reading
        for style,step,first in [("burette",.1,12.13),("pipette",.1,3.32),("cylinder",1,31.2)]:
            for sign in ("凸","凹","平"):
                def h(z):
                    ps,_=reading(Canvas(),guard.Spec(dict(style=style,step=step,reading=z,meniscus=sign)),8,39)
                    return ps["surface"][0][1]
                self.assertAlmostEqual(h(first+step*.1)-h(first),.515 if style=="cylinder" else -.515)

    def test_scale_bounds(self):
        for key,val in [("reading",25.04),("reading",-1),("capacity",12.3),("major",4),("meniscus","倾斜")]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.pic(仪器="滴定管读数",参数={key:val})

    def test_temperature(self):
        from nbdraw.labobserve import thermo_read
        def height(a):
            ps,_=thermo_read(Canvas(),guard.Spec(dict(step=.2,reading=a)),0,13)
            return ps["surface"][0][1]
        self.assertAlmostEqual(height(-.1),13+9+9.5*5.4)
        self.assertAlmostEqual(height(.1)-height(-.1),5.4)
        with self.assertRaisesRegex(ValueError,"分度"):self.pic(仪器="温度计读数",参数={"step":0})

    def test_volumetric(self):
        from nbdraw.labmeasure import volumetric_flask
        for off in (-2,0,1):
            ps,_=volumetric_flask(Canvas(),guard.Spec(dict(level=24+off)),44,6)
            self.assertAlmostEqual(ps["surface"][0][1]-ps["mark"][0][1],off)
        ps,_=volumetric_flask(Canvas(),guard.Spec(dict(liquid=0)),0,0)
        self.assertNotIn("surface",ps)

    def test_manometer_difference(self):
        from nbdraw.labgas import manometer
        for v in (-16,0,12):
            ps,_=manometer(Canvas(),guard.Spec(dict(diff=v)),19,20)
            self.assertEqual(ps["level1"][0][1]-ps["level2"][0][1],v)

    def test_gas_levels(self):
        from nbdraw.labgas import gas_meter
        for v in (-10,0,9):
            ps,_=gas_meter(Canvas(),guard.Spec(dict(diff=v,guide=True)),1,7)
            self.assertAlmostEqual(ps["level"][0][1]-ps["surface"][0][1],v)
        with self.assertRaisesRegex(ValueError,"液位"):
            self.pic(仪器="量气管",参数=dict(level=.16,diff=-18))

    def test_displacement(self):
        self.assertFalse(self.pic(成套="排水量气")[2])
        self.assertFalse(self.pic(items=[dict(kind="gas_bottle",purpose="displace"),dict(kind="cylinder")],
                                  tubes=[{"from":"a.in","dir":"in","open":"left"},["a.out","b.top"]])[2])

    def test_reverse_displacement(self):
        result=self.pic(items=[dict(kind="gas_bottle",purpose="displace"),dict(kind="cylinder")],
                        tubes=[["a.in","b.top"]])
        self.assertIn("短进长出","".join(result[2]))

    def test_external_feed(self):
        result=self.pic(items=[dict(kind="洗气瓶")],tubes=[{"from":"a.out","dir":"in","open":"left"}])
        self.assertIn("长进短出","".join(result[2]))

    def test_empty_displacement(self):
        self.assertTrue(self.pic(仪器="洗气瓶",参数=dict(liquid=0,purpose="displace"))[2])
        with self.assertRaisesRegex(ValueError,"purpose"):
            self.pic(仪器="洗气瓶",参数=dict(purpose="dry"))

    def test_wash_disc(self):
        self.assertTrue(self.pic(仪器="砂芯气体洗瓶",参数=dict(liquid=.01))[2])

    def test_trough_level(self):
        with self.assertRaisesRegex(ValueError,"水面"):self.pic(成套="加热固体排水集气",瓶内水面=68)
        with self.assertRaisesRegex(ValueError,"夹持"):self.pic(仪器="试管",参数=dict(band=1))

    def test_kipp_state(self):
        self.assertFalse(self.pic(成套="启普发生器对照")[2])
        with self.assertRaisesRegex(ValueError,"active"):
            self.pic(仪器="启普发生器",参数=dict(active="开"))

    def test_still(self):
        for h in ("酒精灯","电热套"):
            self.assertFalse(self.pic(成套="蒸馏",加热=h,标水向=False)[2])
        with self.assertRaisesRegex(ValueError,"加热"):self.pic(成套="蒸馏",加热="未知热源")

    def test_reflux_heaters(self):
        for h in ("水浴","电热套","酒精灯","磁力搅拌"):
            self.assertFalse(self.pic(成套="回流",加热=h,标水向=True,温度计=True,滴加="试液")[2])

    def test_socket_limits(self):
        with self.assertRaisesRegex(ValueError,"最多"):
            self.pic(成套="回流",温度计=True,滴加="试液",通入="氮气")

    def test_rf(self):
        from nbdraw.labseparate import developing
        for style in ("jar","paper","plate"):
            ps,_=developing(Canvas(),guard.Spec(dict(style=style,spots=[[0,.35,1]])),10,12)
            y0=ps['origin'][0][1]
            travel=ps['front'][0][1]-y0
            for j,v in enumerate((0,.35,1)):
                self.assertAlmostEqual(ps[f"spot1_{j+1}"][0][1],y0+v*travel)

    def test_spot_bounds(self):
        with self.assertRaisesRegex(ValueError,"Rf"):self.pic(仪器="TLC",参数=dict(spots=[[1.25]]))
        with self.assertRaisesRegex(ValueError,"色带"):self.pic(成套="柱层析",色带=[-.8])

    def test_wire_not_hose(self):
        with self.assertRaisesRegex(ValueError,"导线"):
            self.pic(items=[dict(kind="电压表"),dict(kind="板状电极")],
                     tubes=[{"from":"a.left","to":"b.contact","wire":True,"sleeve":True}])

    def test_power_labels(self):
        for rev in (False,True):
            for show in (False,True):
                self.assertFalse(self.pic(成套="隔膜电解池",左负=rev,标极性=show)[2])
                names=[k.get("data-name","") for k in ET.parse(self.dir/"图.svg").findall(".//{*}g")]
                self.assertEqual(len([v for v in names if v.startswith("导线 ")]),2)
        with self.assertRaisesRegex(ValueError,"隔膜"):self.pic(成套="隔膜电解池",隔膜=False,膜名="X")

    def test_meter(self):
        with self.assertRaisesRegex(ValueError,"指针|needle"):
            self.pic(成套="盐桥原电池",指针=1.2)

    def test_device_request(self):
        for text in ("要画一支球形冷凝管","请画滴定管读数图，不要答案","需要实验装置图"):
            self.assertTrue(figures.requests_apparatus(text))
        for text in ("不画实验装置图","补上滴定曲线","请绘制电化学实验装置图","无需画量筒"):
            self.assertFalse(figures.requests_apparatus(text))



if __name__ == "__main__":
    unittest.main()
