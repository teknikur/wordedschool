

export async function loadData() {
    const[rootsRes, morphemesRes] = await Promise.all([
        fetch("./data/roots.json"),
        fetch("./data/morphemes.json"),
    ]);
    if (!rootsRes.ok) {
        throw new Error(`Failed to load roots.json (HTTP ${rootsRes.status})`);
    }
    if (!morphemesRes.ok) {
        throw new Error(`Failed to load morphemes.json (HTTP ${morphemesRes.status})`)
    }
    const [roots,morphemes] = await Promise.all([
        rootsRes.json(),
        morphemesRes.json(),
    ])
    
    const prefixes = morphemes.filter((m)=>m.type==="prefix");
    const suffixes = morphemes.filter((m)=>m.type==="suffix");

    return{roots,prefixes,suffixes};
}

export function joinPrefix(prefix, stem) {
    const s = (stem ?? "").trim().toLowerCase();
    if (!s) {
        return "";
    }
    let p = (prefix?.text??"").trim().toLowerCase();
    if(!p){
        return s;
    } 

    const first = s[0];
    if (p==="in") {
        if ("pbm".includes(first)) {//(first==="p")||first===("b")||first===("m")
            p="im";
        }
        else if (first==="l") {
            p="il";
        }
        else if (first==="r") {
            p="ir";
        }
    }
    return p+s;
}
export function joinSuffix(stem, suffix, root={}) {
    let s = (stem ?? "").trim().toLowerCase();

    const suf = (suffix.text ?? "").trim().toLowerCase();
    if (!suf) {
        return s;
    }
    const endsWithVowel = /[aeiou]$/i.test(s)&&!/qu$/i.test(s);
    const endsWithConsonantY = /[^aeiou]y$/i.test(s);
    
    const startsWithVowel = suffix?.startsWithVowel ?? /^[aeiou]/i.test(suf);
    

    if (root?.linkingVowel&&!endsWithVowel&&!startsWithVowel) {
        s= s+ root.linkingVowel; //or maybe establish a position like "mid"?
    }
    else if (s.endsWith("e")&&startsWithVowel) {
        s= s.slice(0,-1)

    }
    else if (endsWithConsonantY&&!suf.startsWith("i")) {
        s= s.slice(0,-1)+"i";
    }
    return s + suffix.text;
}