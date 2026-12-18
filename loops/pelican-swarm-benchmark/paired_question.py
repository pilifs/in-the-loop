"""Reopen a saved workshop question. Its wording and navigation are untrusted data."""
from urllib.parse import parse_qsl

from itl_inference import decode, encode, pin, require

WHEN = {"0":"reopen","1":"first","-1":"terminal"}
SETTINGS = {"keep","rule","cap"}
MEASURES = ("reversed","first","majority","agreed","unchanged","passed","repeat")


class Workshop:
    """Keep the selection and saved policy tied to one study and its vocabulary."""
    def __init__(self,name,question,policy,dimensions,picks,*,extra=(),sources=None):
        self.name,self.question,self.policy = name,question,policy
        self.dimensions,self.sources = dimensions,sources
        self.measures = (*MEASURES,*extra)
        self.options = dict.fromkeys(dimensions.values(),(True,False))
        self.options.update(step=WHEN.values(),pick=picks,room=range(1,11))

    def validate(self,q):
        require(isinstance(q,dict) and isinstance(q.get("where"),dict) and "measure" in q,
                "expected a paired query")
        options = self.options
        require(q["measure"] in self.measures and q==dict(self.question,where=q["where"],measure=q["measure"])
                and "step" in q["where"],"expected a paired reading at one step")
        for k,v in q["where"].items():
            require(k in options and any(encode(v)==encode(choice) for choice in options[k]),"unknown reading filter")

    def step(self,data,t,params):
        if data.get(self.name+"Interrupted"):
            require(params["step"] in ("0","1") and params["when"] in ("0","1") and not params["pick"],
                    "decision not reached")
        require(params["step"]=="0" or (t and (params["step"] in ("1","-1") or
                params["step"]=="2" and any(len(t[a])==3 for a in self.question["arms"]))),"unknown debate")
        return WHEN.get(params["when"])

    def boolean(self,field):
        return self.options[field]==(True,False)

    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=10+len(self.dimensions))
        params = dict(pairs)
        required = {self.name+"1","story","turn","step","when","test","filter",*self.dimensions}
        require(len(params)==len(pairs) and set(params) in (required,required|SETTINGS)
                and params[self.name+"1"]==h.revision,"wrong view or revision")
        story,turn = params["story"],params["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and turn in case["events"],"turn outside story")
        t = case.get(self.name)
        where = dict(step=self.step(data,t,params))
        for name,field in self.dimensions.items():
            value = params[name]
            if value:
                if name=="room":
                    require(value in map(str,range(1,11)),"unknown room")
                    value = int(value)
                elif name=="texts":
                    value = {"same":True,"diff":False}.get(value)
                elif self.boolean(field):
                    value = {"true":True,"false":False}.get(value)
                where[field] = value
        query = dict(self.question,where=where,measure=params["test"])
        self.validate(query)
        # The examples dropdown is navigation only. Recompute the full selection,
        # including when the cited story is outside the selected population.
        result = dict(story=story,turn=turn,query=query,counts=h.watch_patterns(**query).directions(),
                      example_filter_unchecked=params["filter"])
        if t:
            result["observations"] = [h[f"{self.name}/{where['step']}/{a}/{story}"] for a in self.question["arms"]]
            result["in_scope"] = all(all(r["facts"].get(k)==v for k,v in where.items())
                                     for r in result["observations"])
        else:
            result["in_scope"] = False
        if "rule" in params:
            require(t and self.policy and params["cap"] in ("1","2","3"),"scenario outside comparison")
            replay = self.policy.replay(data,params["keep"],params["rule"],int(params["cap"]))
            result.update(policy=replay["selected"],path=next(s for s in replay["stories"] if s["story"]==story))
        try:
            result["input"] = h["prompt/"+turn]
        except KeyError:
            result["gap"] = "no prompt under this ID"
        return result

    def answer(self,h,data,raw,*,binary=None):
        require(len(raw)<=32768,"oversize question")
        question = decode(raw)
        require(isinstance(question,dict) and question.get("format")==f"pelican-{self.name}/1"
                and isinstance(question.get("question"),str) and len(question["question"])<=3000
                and set(question) in ({"format","question","view"},{"format","question","view","other"}),
                "invalid question")
        refs = [question[k] for k in ("other","view") if k in question]
        require(len(refs)==1 or refs[0]!=refs[1],"duplicate view")
        views = [self.inspect(h,data,v) for v in refs]
        result = dict(revision=h.revision,sha256=pin(raw),question=question["question"],views=views)
        if binary and (self.sources or len(views)==2):
            targets = [v["input"]["id"] for v in views if "input" in v]
            with h.native(binary) as engine:
                if len(targets)==2:
                    result["comparison"] = engine.input_diffs([targets])["comparisons"][0]
                if targets and self.sources:
                    sources = self.sources(data,views)
                    if sources:
                        result["direct"] = engine.occurrences(sources,targets)
                        self.explain(engine,data,views,result)
        return result

    def explain(self,engine,data,views,result):
        """A domain can add paths specific to its saved question."""
