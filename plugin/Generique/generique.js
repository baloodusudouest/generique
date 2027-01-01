// Générique 0.3.0 — page /plugin/generique de Stash : mesures, lexique des tags, tags en français.
// Sans JSX ni construction : React de Stash par PluginApi. Les écritures passent par generique.py, qui
// les refuse tant que le réglage du plugin ne les autorise pas.
(function () {
  "use strict";

  const PluginApi = window.PluginApi;
  if (!PluginApi) return;
  const React = PluginApi.React;
  const h = React.createElement;
  const { useState, useEffect, useMemo, useCallback, useRef } = React;
  const { NavLink, Link } = PluginApi.libraries.ReactRouterDOM;

  const ID = "Generique";
  const ROUTE = "/plugin/generique";
  const TACHE = "Générique : calculer (à blanc)";
  const PAR_PAGE = 50;

  // --- appels à Stash -------------------------------------------------------------------------------------

  function adresse(chemin) {
    const base = document.querySelector("base");
    const racine = base && base.href ? base.href : window.location.origin + "/";
    return new URL(chemin.replace(/^\//, ""), racine).toString();
  }

  async function graphql(query, variables) {
    const r = await fetch(adresse("/graphql"), {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ query, variables: variables || {} }),
    });
    let corps;
    try {
      corps = await r.json();
    } catch (e) {
      throw new Error(`Stash a répondu ${r.status} sans JSON`);
    }
    if (corps.errors && corps.errors.length) throw new Error(corps.errors.map((e) => e.message).join(" ; "));
    return corps.data;
  }

  async function operation(mode, args) {
    const d = await graphql("mutation O($p: ID!, $a: Map) { runPluginOperation(plugin_id: $p, args: $a) }",
      { p: ID, a: Object.assign({ mode }, args || {}) });
    let s = d.runPluginOperation;
    if (typeof s === "string") {
      try { s = JSON.parse(s); } catch (e) { /* texte brut */ }
    }
    if (s && typeof s === "object" && s.error) throw new Error(s.error);
    return s && typeof s === "object" && "output" in s ? s.output : s;
  }

  // --- petits morceaux ------------------------------------------------------------------------------------

  const nombre = (n) => (n || 0).toLocaleString("fr-FR");
  const pluriel = (n, mot) => `${nombre(n)} ${mot}${n > 1 ? "s" : ""}`;
  const pourcent = (n, total) => (total ? `${Math.round((100 * n) / total)} %` : "");
  const sansAccent = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  function duree(s) {
    if (!s) return "";
    const m = Math.floor(s / 60);
    return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}` : `${m} min`;
  }
  function date(iso) {
    const d = new Date(iso);
    return iso && !isNaN(d) ? d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "";
  }
  function pastille(texte, sorte) {
    return h("span", { className: `gen-pastille gen-${sorte || "neutre"}` }, texte);
  }
  function Tableau({ titre, lignes, total }) {
    return h("section", { className: "gen-bloc" }, h("h4", null, titre),
      h("table", { className: "table table-sm gen-table" }, h("tbody", null, lignes.map(([nom, n, note]) =>
        h("tr", { key: nom }, h("th", { scope: "row" }, nom, note ? h("small", null, note) : null),
          h("td", null, nombre(n)), h("td", null, total ? pourcent(n, total) : ""))))));
  }

  const CLASSES = {
    exacte: ["Même fichier (MD5 ou OSHASH)", "sûre, par lot", "ok"],
    visuelle: ["Même image (PHASH), durée proche, confirmée", "sûre, par lot", "ok"],
    a_voir: ["Trouvée, mais à vérifier", "une par une", "attention"],
    rien: ["Empreinte inconnue des bases", "autres sources", "neutre"],
    sans_empreinte: ["Aucune empreinte calculée dans Stash", "à générer", "neutre"],
    non_verifiee: ["Pas vérifiée (base en erreur)", "à relancer", "alerte"],
  };
  const MANQUES = {
    titre: "Titre", date: "Date", studio: "Studio", performers: "Performers", tags: "Tags", resume: "Résumé", lien: "Lien vers une base",
    description: "Description", image: "Image", parent: "Catégorie (tag parent)", photo: "Photo", naissance: "Date de naissance",
    pays: "Pays", biographie: "Biographie", adresses: "Adresses", logo: "Logo", reseau: "Réseau", pochette: "Pochette",
  };
  const manques = (v) => Object.keys(v || {}).map((k) => [MANQUES[k] || k, v[k]]);

  // --- onglet Mesures -------------------------------------------------------------------------------------

  function Mesures({ resume, exemples }) {
    if (!resume) return h("p", { className: "gen-vide" }, "Aucun calcul pour l'instant. Lance « Calculer » : Stash sera seulement lu.");
    const s = resume.scenes, t = resume.temps_humain, x = resume.textes;
    const listes = resume.listes_doublons;
    return h("div", null,
      h("section", { className: "gen-bloc gen-large" },
        h("h4", null, `${nombre(s.non_liees)} scènes sans lien, sur ${nombre(s.total)}`),
        h("table", { className: "table table-sm gen-table" }, h("tbody", null, Object.keys(CLASSES).filter((c) => s.classes[c]).map((c) =>
          h("tr", { key: c }, h("th", { scope: "row" }, CLASSES[c][0]), h("td", null, nombre(s.classes[c])),
            h("td", null, pourcent(s.classes[c], s.non_liees)), h("td", null, pastille(CLASSES[c][1], CLASSES[c][2])))))),
        h("p", { className: "gen-note" }, Object.keys(s.bases).map((b) => {
          const e = s.bases[b];
          return `${b} : ${pluriel(e.trouvees, "scène")} trouvée${e.trouvees > 1 ? "s" : ""}${e.erreurs ? `, ${pluriel(e.erreurs, "erreur")}` : ""}${e.arretee ? " (arrêtée)" : ""}`;
        }).join(" · "), s.sans_phash ? ` · ${pluriel(s.sans_phash, "scène")} sans PHASH : la tâche « Générer » de Stash peut le calculer.` : "")),
      h("div", { className: "gen-grille" },
        h(Tableau, { titre: "Scènes : champs vides", lignes: manques(s.vides), total: s.total }),
        h(Tableau, { titre: `Tags : ${nombre(resume.tags.total)}, dont ${nombre(resume.tags.utilises)} utilisés`, lignes: manques(resume.tags.vides), total: resume.tags.total }),
        h(Tableau, { titre: `Performers : ${nombre(resume.performers.total)}`, lignes: manques(resume.performers.vides), total: resume.performers.total }),
        h(Tableau, { titre: `Studios : ${nombre(resume.studios.total)}`, lignes: manques(resume.studios.vides), total: resume.studios.total }),
        h(Tableau, { titre: `Groupes : ${nombre(resume.groupes.total)}`, lignes: manques(resume.groupes.vides), total: resume.groupes.total }),
        h(Tableau, { titre: "Textes déjà présents", lignes: [["Résumés de scènes", x.resumes, `${nombre(Math.round(x.caracteres / 1000))} 000 caractères`],
          ["Résumés de groupes", x.groupes], ["Biographies", x.performers], ["Descriptions de studios", x.studios], ["Descriptions de tags", x.tags]] }),
        h("section", { className: "gen-bloc" }, h("h4", null, "Temps de validation estimé"),
          h("table", { className: "table table-sm gen-table" }, h("tbody", null,
            h("tr", null, h("th", null, "Scènes à voir"), h("td", null, duree(t.scenes) || "0 min")),
            h("tr", null, h("th", null, "Doublons"), h("td", null, duree(t.doublons) || "0 min")),
            h("tr", null, h("th", null, "Lexique des tags"), h("td", null, duree(t.tags) || "0 min")))),
          h("p", { className: "gen-note" }, `Hypothèse : ${t.hypothese.scene_a_voir} s par scène, ${t.hypothese.doublon} s par doublon, ${t.hypothese.tag} s par tag.`))),
      h("section", { className: "gen-bloc gen-large" }, h("h4", null, "Exemples à vérifier"),
        h("p", { className: "gen-note" }, "Les deux premières sortes iraient dans les lots : dis-moi si l'une d'elles se trompe."),
        exemples.length ? h("ul", { className: "gen-exemples" }, exemples.map((e) => h("li", { key: e.id },
          e.image ? h("img", { src: adresse(e.image), alt: "", loading: "lazy" }) : null,
          h("div", null, pastille(CLASSES[e.classe][0], CLASSES[e.classe][2]),
            h("p", null, h("b", null, "Stash : "), h(Link, { to: `/scenes/${e.id}` }, e.titre || `scène ${e.id}`), ` — ${[e.studio, e.date, duree(e.duree)].filter(Boolean).join(", ")}`),
            e.trouves.map((r, i) => h("p", { key: i }, h("b", null, `${e.base} : `), `${r.titre || "?"} — ${[r.studio, r.date, duree(r.duree)].filter(Boolean).join(", ")}`)))))) : h("p", { className: "gen-vide" }, "Aucune scène trouvée par empreinte.")),
      ["tags", "performers", "studios"].filter((k) => listes[k].length).map((k) =>
        h("details", { key: k, className: "gen-bloc gen-large" },
          h("summary", null, `Doublons possibles, ${k} : ${nombre(resume[k].doublons)}`),
          h("ul", { className: "gen-doublons" }, listes[k].map((x2, i) => h("li", { key: i }, pastille(x2.motif), " ",
            x2.fiches.map((f, j) => h(React.Fragment, { key: f.id }, j ? " / " : "", h(Link, { to: `/${k}/${f.id}` }, f.nom), ` (${nombre(f.scenes)})`))))))));
  }

  // --- relecture du lexique hors de la page ------------------------------------------------------------------

  // Stash est ouvert en http : navigator.clipboard n'y existe pas, d'où la copie par le champ de texte.
  function Relecture({ occupe, coller }) {
    const [texte, setTexte] = useState("");
    const [note, setNote] = useState("");
    const champ = useRef(null);
    const copier = async () => {
      try {
        const r = await operation("lexique_copier");
        setTexte(r.texte);
        setTimeout(() => {
          const c = champ.current;
          if (!c) return;
          c.focus();
          c.select();
          let fait = false;
          try { fait = document.execCommand("copy"); } catch (e) { /* copie refusée : le texte reste sélectionné */ }
          setNote(fait ? `${pluriel(r.texte ? r.texte.split("\n").length : 0, "ligne")} copiée(s).` : "Texte sélectionné : Ctrl+C pour le copier.");
        }, 50);
      } catch (e) {
        setNote(e.message);
      }
    };
    return h("details", { className: "gen-bloc gen-large gen-relecture" }, h("summary", null, "Copier ou coller tout le lexique"),
      h("p", { className: "gen-note" }, "Une ligne par tag : numéro | anglais | français | catégorie. Les lignes collées deviennent des propositions ; celles que tu as validées ne changent pas."),
      h("textarea", { ref: champ, className: "form-control text-input", rows: 8, "aria-label": "Lexique en texte", spellCheck: false, value: texte, onChange: (e) => { setTexte(e.target.value); setNote(""); } }),
      h("div", { className: "gen-actions" },
        h("button", { className: "btn btn-secondary", onClick: copier }, "Copier le lexique"),
        h("button", { className: "btn btn-primary", disabled: occupe || !texte.trim(), onClick: async () => { if (await coller(texte)) setTexte(""); } }, "Reprendre les lignes collées"),
        note ? h("span", { role: "status" }, note) : null));
  }

  // --- onglet Lexique -------------------------------------------------------------------------------------

  const FILTRES = [["a_valider", "À valider"], ["collision", "Même nom"], ["vide", "Sans proposition"], ["valide", "Validés"], ["tout", "Tous"]];
  function garde(l, filtre) {
    if (filtre === "a_valider") return !l.valide && !!l.fr;
    if (filtre === "collision") return l.collisions.length > 0;
    if (filtre === "vide") return !l.fr;
    return filtre === "valide" ? l.valide : true;
  }

  function Ligne({ l, categories, changer, valider, occupe }) {
    return h("li", { className: l.valide ? "gen-validee" : "" },
      h("div", { className: "gen-en" }, h(Link, { to: `/tags/${l.id}` }, l.en), h("small", null, pluriel(l.scenes, "scène")),
        l.alerte ? pastille(l.alerte, "alerte") : null,
        l.fusion ? pastille(`à fusionner avec ${l.fusion}`) : null,
        l.collisions.length ? pastille(`même nom que ${l.collisions.slice(0, 3).join(", ")}${l.collisions.length > 3 ? "…" : ""}`, "attention") : null),
      h("input", { type: "text", className: "form-control form-control-sm text-input", "aria-label": `Nom français de ${l.en}`, maxLength: 80,
        value: l.garder ? l.en : l.fr, disabled: l.garder, onChange: (e) => changer(l.id, { fr: e.target.value }) }),
      h("label", { className: "gen-garder" }, h("input", { type: "checkbox", checked: !!l.garder,
        onChange: (e) => changer(l.id, { garder: e.target.checked, fr: !e.target.checked && l.fr === l.en ? "" : l.fr }) }), "garder l'anglais"),
      h("select", { className: "form-control form-control-sm input-control", "aria-label": `Catégorie de ${l.en}`, value: l.categorie || "", onChange: (e) => changer(l.id, { categorie: e.target.value }) },
        h("option", { value: "" }, "Catégorie…"), categories.map((c) => h("option", { key: c, value: c }, c))),
      h("button", { className: `btn btn-sm ${l.valide ? "btn-secondary" : "btn-success"}`, disabled: occupe || (!l.fr && !l.garder),
        onClick: () => valider([Object.assign({}, l, { valide: !l.valide })]) }, l.valide ? "Rouvrir" : "Valider"));
  }

  function Lexique({ lignes, categories, occupe, lancer, enregistrer, coller }) {
    const [modifs, setModifs] = useState({});
    const [filtre, setFiltre] = useState("a_valider");
    const [cherche, setCherche] = useState("");
    const [page, setPage] = useState(0);
    const compte = useMemo(() => Object.fromEntries(FILTRES.map(([f]) => [f, lignes.filter((l) => garde(l, f)).length])), [lignes]);
    const voulues = useMemo(() => {
      const c = sansAccent(cherche);
      return lignes.filter((l) => garde(l, filtre) && (!c || sansAccent(l.en).includes(c) || sansAccent(l.fr).includes(c)));
    }, [lignes, filtre, cherche]);
    const pages = Math.max(1, Math.ceil(voulues.length / PAR_PAGE));
    const ici = Math.min(page, pages - 1);
    const visibles = voulues.slice(ici * PAR_PAGE, (ici + 1) * PAR_PAGE).map((l) => Object.assign({}, l, modifs[l.id]));
    const changer = (id, x) => setModifs((m) => Object.assign({}, m, { [id]: Object.assign({}, m[id], x) }));
    const valider = async (ls) => {
      if (await enregistrer(ls.map(({ id, fr, garder, categorie, valide }) => ({ id, fr, garder, categorie, valide })))) {
        setModifs((m) => { const n = Object.assign({}, m); ls.forEach((l) => delete n[l.id]); return n; });
      }
    };
    const enLot = visibles.filter((l) => !l.valide && (l.fr || l.garder) && !l.collisions.length);
    return h("div", null,
      h("div", { className: "gen-actions" },
        h("button", { className: "btn btn-primary", disabled: occupe, onClick: () => lancer("lexique_proposer") }, lignes.length ? "Compléter les propositions" : "Proposer le lexique"),
        h("span", null, "Le nom français remplacera le nom du tag, l'anglais deviendra un alias. Rien ne change dans Stash avant l'onglet Tags.")),
      lignes.length ? h(React.Fragment, null,
        h(Relecture, { occupe, coller }),
        h("div", { className: "gen-filtres", role: "group", "aria-label": "Filtrer le lexique" }, FILTRES.map(([f, nom]) =>
          h("button", { key: f, className: `btn btn-sm ${filtre === f ? "btn-primary" : "btn-secondary"}`, "aria-pressed": filtre === f, onClick: () => { setFiltre(f); setPage(0); } }, `${nom} (${nombre(compte[f])})`)),
          h("input", { type: "search", className: "form-control form-control-sm text-input", placeholder: "Chercher un tag", "aria-label": "Chercher un tag", value: cherche, onChange: (e) => { setCherche(e.target.value); setPage(0); } })),
        visibles.length ? h("ul", { className: "gen-lexique" }, visibles.map((l) => h(Ligne, { key: l.id, l, categories, changer, valider, occupe })))
          : h("p", { className: "gen-vide" }, "Rien dans cette liste."),
        h("div", { className: "gen-actions" },
          h("button", { className: "btn btn-success", disabled: occupe || !enLot.length, onClick: () => valider(enLot.map((l) => Object.assign({}, l, { valide: true }))) }, `Valider ces ${pluriel(enLot.length, "ligne")}`),
          h("button", { className: "btn btn-secondary", disabled: ici === 0, onClick: () => setPage(ici - 1) }, "Précédents"),
          h("span", null, `page ${ici + 1} sur ${pages}`),
          h("button", { className: "btn btn-secondary", disabled: ici + 1 >= pages, onClick: () => setPage(ici + 1) }, "Suivants")),
        h("p", { className: "gen-note" }, "Les tags qui auraient le même nom ne sont pas validés en lot : chacun se tranche à la main.")) : null);
  }

  // --- onglet Tags : écrire dans Stash ------------------------------------------------------------------------

  const ETATS = [["a_faire", "À faire"], ["bloque", "Bloqués"], ["fait", "Faits"]];

  function Fusions({ lignes, faites, pret, fusionner }) {
    const [non, setNon] = useState({});
    const possibles = lignes.filter((l) => l.cible);
    const choisies = possibles.filter((l) => !non[l.id]);
    return h("details", { className: "gen-bloc gen-large gen-fusions" }, h("summary", null, `Doublons à fusionner : ${nombre(lignes.length)}`),
      h("p", { className: "gen-note" }, "Le tag de gauche disparaît : ses scènes, ses alias, ses sous-tags et ses liens passent à celui de droite. Une fusion ne s'annule pas ici, seulement en restaurant la sauvegarde. Décoche ce que tu veux garder."),
      h("div", { className: "gen-actions" },
        h("button", { className: "btn btn-danger", disabled: !pret || !choisies.length,
          onClick: () => { if (window.confirm(`Fusionner ${choisies.length} tags ? C'est définitif : seule la sauvegarde permet de revenir en arrière.`)) fusionner(choisies); } }, choisies.length === 1 ? "Fusionner le tag coché" : `Fusionner les ${pluriel(choisies.length, "tag")} cochés`),
        h("button", { className: "btn btn-secondary", onClick: () => setNon({}) }, "Tout cocher"),
        h("button", { className: "btn btn-secondary", onClick: () => setNon(Object.fromEntries(possibles.map((l) => [l.id, true]))) }, "Tout décocher")),
      h("ul", { className: "gen-plan gen-coches" }, lignes.map((l) => h("li", { key: l.id },
        h("label", null, h("input", { type: "checkbox", checked: !!l.cible && !non[l.id], disabled: !l.cible, onChange: () => setNon((n) => Object.assign({}, n, { [l.id]: !n[l.id] })) }),
          h("span", null, `${l.nom} (${pluriel(l.scenes, "scène")}) → ${l.vers}${l.cible ? ` (${pluriel(l.scenes_cible, "scène")})` : ""}`)),
        l.raison ? pastille(l.raison, "attention") : null))),
      faites.length ? h("p", { className: "gen-note" }, `Déjà fusionnés : ${faites.slice(0, 100).map((f) => `${f.de} → ${f.vers}`).join(", ")}.`) : null);
  }

  function Descriptions({ occupe, coller }) {
    const [texte, setTexte] = useState("");
    return h("details", { className: "gen-bloc gen-large gen-relecture" }, h("summary", null, "Coller des descriptions"),
      h("p", { className: "gen-note" }, "Une ligne par tag : nom anglais | description. Elles apparaissent ensuite dans « À faire » et ne remplacent jamais une description déjà remplie."),
      h("textarea", { className: "form-control text-input", rows: 6, "aria-label": "Descriptions en texte", spellCheck: false, value: texte, onChange: (e) => setTexte(e.target.value) }),
      h("button", { className: "btn btn-primary", disabled: occupe || !texte.trim(), onClick: async () => { if (await coller(texte)) setTexte(""); } }, "Reprendre les descriptions"));
  }

  function Tags() {
    const [d, setD] = useState(null);
    const [etat, setEtat] = useState("a_faire");
    const [page, setPage] = useState(0);
    const [note, setNote] = useState(null);
    const [avance, setAvance] = useState(null);
    const arret = useRef(false);
    const vivant = useRef(true);
    const charger = useCallback(async () => {
      try {
        const x = await operation("tags_lire");
        if (vivant.current) setD(x);
      } catch (e) {
        if (vivant.current) setNote({ erreur: true, texte: e.message });
      }
    }, []);
    useEffect(() => { vivant.current = true; charger(); return () => { vivant.current = false; arret.current = true; }; }, [charger]);
    if (!d) return h("p", { className: "gen-note" }, note ? note.texte : "Chargement…");

    const occupe = !!avance;
    const aFaire = d.plan.filter((l) => l.etat === "a_faire");
    const petits = aFaire.filter((l) => l.scenes > 0).slice(-5);
    const actifs = d.historique.filter((e) => e.etat !== "annulé");
    const pret = d.ecritures && d.sauvegarde_valable && !occupe;

    // Par petits paquets : on peut arrêter entre deux, et fermer la page n'interrompt jamais une fiche en cours d'écriture.
    const derouler = async (mode, cle, liste, fini) => {
      arret.current = false;
      setNote(null);
      let faits = 0;
      const refuses = [];
      try {
        for (let i = 0; i < liste.length && !arret.current; i += d.par_appel) {
          if (vivant.current) setAvance({ fait: i, total: liste.length });
          const r = await operation(mode, { [cle]: JSON.stringify(liste.slice(i, i + d.par_appel)) });
          faits += r.faits;
          refuses.push(...r.refuses);
          if (r.refuses.length >= d.par_appel) throw new Error(`Arrêté, tout un paquet est refusé : ${r.refuses[0].raison}`);
        }
        if (vivant.current) setNote({ erreur: refuses.length > 0, texte: `${fini(faits)}.${refuses.length ? ` ${nombre(refuses.length)} refus : ${refuses.slice(0, 3).map((x) => x.raison).join(" ; ")}` : ""}` });
      } catch (e) {
        if (vivant.current) setNote({ erreur: true, texte: `${e.message} (${fini(faits)} avant l'arrêt)` });
      }
      if (vivant.current) setAvance(null);
      await charger();
    };
    const appliquer = (lignes) => derouler("tags_appliquer", "ids", lignes.map((l) => l.id), (n) => `${pluriel(n, "tag")} ${n > 1 ? "modifiés" : "modifié"}`);
    const annuler = (es) => derouler("tags_annuler", "numeros", es.map((e) => e.n), (n) => `${pluriel(n, "tag")} remis comme avant`);
    const fusionner = (lignes) => derouler("tags_fusionner", "ids", lignes.map((l) => l.id), (n) => `${pluriel(n, "tag")} ${n > 1 ? "fusionnés" : "fusionné"}`);
    const lier = () => derouler("tags_liens", "ids", d.a_lier, (n) => `${pluriel(n, "lien")} StashDB ${n > 1 ? "trouvés" : "trouvé"}, à appliquer ci-dessous`);
    const coller = async (texte) => {
      try {
        setNote({ texte: (await operation("descriptions_coller", { texte })).message });
        await charger();
        return true;
      } catch (e) {
        setNote({ erreur: true, texte: e.message });
        return false;
      }
    };
    const sauver = async () => {
      setAvance({ fait: 0, total: 0 });
      setNote(null);
      try {
        setNote({ texte: (await operation("tags_sauvegarder")).message });
      } catch (e) {
        setNote({ erreur: true, texte: e.message });
      }
      setAvance(null);
      await charger();
    };
    const voulues = d.plan.filter((l) => l.etat === etat);
    const pages = Math.max(1, Math.ceil(voulues.length / PAR_PAGE));
    const ici = Math.min(page, pages - 1);
    return h("div", null,
      !d.ecritures ? h("div", { className: "alert alert-warning", role: "status" }, "Écritures coupées : tu peux tout regarder, rien ne sera modifié. Pour les allumer : Réglages › Plugins › Générique › Autoriser les écritures, puis recharge la page.") : null,
      note ? h("div", { className: `alert ${note.erreur ? "alert-danger" : "alert-success"}`, role: "status" }, note.texte) : null,
      h("section", { className: "gen-bloc gen-large" }, h("h4", null, "Écrire dans Stash"),
        h("p", { className: "gen-note" }, d.sauvegarde ? `Dernière sauvegarde par Générique : ${date(d.sauvegarde)}${d.sauvegarde_valable ? "." : ", à refaire (plus de douze heures)."}` : "Aucune sauvegarde faite par Générique : c'est la première chose à faire."),
        h("div", { className: "gen-actions" },
          h("button", { className: "btn btn-primary", disabled: !d.ecritures || occupe, onClick: sauver }, "Sauvegarder Stash"),
          h("button", { className: "btn btn-secondary", disabled: !pret || !petits.length, onClick: () => appliquer(petits) }, `Essayer ${pluriel(petits.length, "tag")}`),
          h("button", { className: "btn btn-secondary", disabled: !pret || !aFaire.length,
            onClick: () => { if (window.confirm(`Modifier ${aFaire.length} tags dans Stash ? Chaque changement peut être annulé.`)) appliquer(aFaire); } }, `Appliquer tout (${nombre(aFaire.length)})`),
          occupe && avance.total ? h("button", { className: "btn btn-danger", onClick: () => { arret.current = true; } }, "Arrêter") : null,
          occupe ? h("span", { role: "status" }, avance.total ? `${nombre(avance.fait)} sur ${nombre(avance.total)}…` : "Sauvegarde en cours…") : null)),
      h(Descriptions, { occupe, coller }),
      d.a_lier.length ? h("section", { className: "gen-bloc gen-large" }, h("h4", null, "Liens StashDB"),
        h("p", { className: "gen-note" }, `${pluriel(d.a_lier.length, "tag")} sans lien, pas encore cherchés. La recherche ne change rien dans Stash.`),
        h("button", { className: "btn btn-secondary", disabled: occupe, onClick: lier }, "Chercher les liens")) : null,
      d.fusions.length || d.fusionnes.length ? h(Fusions, { lignes: d.fusions, faites: d.fusionnes, pret, fusionner }) : null,
      h("div", { className: "gen-filtres", role: "group", "aria-label": "Filtrer les tags" }, ETATS.map(([e, nom]) =>
        h("button", { key: e, className: `btn btn-sm ${etat === e ? "btn-primary" : "btn-secondary"}`, "aria-pressed": etat === e, onClick: () => { setEtat(e); setPage(0); } },
          `${nom} (${nombre(d.plan.filter((l) => l.etat === e).length)})`))),
      voulues.length ? h("ul", { className: "gen-plan" }, voulues.slice(ici * PAR_PAGE, (ici + 1) * PAR_PAGE).map((l) => h("li", { key: l.id },
        h("div", { className: "gen-en" }, h(Link, { to: `/tags/${l.id}` }, l.nom), l.vers !== l.nom ? ` → ${l.vers}` : "", h("small", null, pluriel(l.scenes, "scène")), l.description ? h("small", { className: "gen-desc" }, l.description) : null),
        h("div", null, l.raison ? pastille(l.raison, "attention") : l.etat === "a_faire" && l.ajouts.length ? `+ ${l.ajouts.join(", ")}` : l.categorie),
        l.etat === "a_faire" ? h("button", { className: "btn btn-sm btn-secondary", disabled: !pret, onClick: () => appliquer([l]) }, "Appliquer") : h("span"))))
        : h("p", { className: "gen-vide" }, "Aucun tag dans cette liste."),
      pages > 1 ? h("div", { className: "gen-actions" },
        h("button", { className: "btn btn-secondary", disabled: ici === 0, onClick: () => setPage(ici - 1) }, "Précédents"), h("span", null, `page ${ici + 1} sur ${pages}`),
        h("button", { className: "btn btn-secondary", disabled: ici + 1 >= pages, onClick: () => setPage(ici + 1) }, "Suivants")) : null,
      d.historique.length ? h("details", { className: "gen-bloc gen-large" }, h("summary", null, `Historique : ${pluriel(d.historique.length, "changement")}`),
        h("div", { className: "gen-actions gen-historique" }, h("button", { className: "btn btn-danger", disabled: !d.ecritures || occupe || !actifs.length,
          onClick: () => { if (window.confirm(`Remettre ${actifs.length} tags comme avant ? Les tags de catégorie créés restent.`)) annuler(actifs); } }, `Tout annuler (${nombre(actifs.length)})`)),
        h("ul", { className: "gen-plan" }, d.historique.slice(0, 200).map((e) => h("li", { key: e.n },
          h("div", { className: "gen-en" }, h(Link, { to: `/tags/${e.id}` }, e.avant !== e.apres ? `${e.avant} → ${e.apres}` : `${e.apres} (fiche complétée)`), h("small", null, date(e.date))), h("div", null, e.etat),
          e.etat !== "annulé" ? h("button", { className: "btn btn-sm btn-secondary", disabled: !d.ecritures || occupe, onClick: () => annuler([e]) }, "Annuler") : h("span"))))) : null);
  }

  // --- page -----------------------------------------------------------------------------------------------

  function Page() {
    const [d, setD] = useState(null);
    const [onglet, setOnglet] = useState("mesures");
    const [message, setMessage] = useState(null);
    const [occupe, setOccupe] = useState(false);
    const [travail, setTravail] = useState(null);
    const vivant = useRef(true);
    useEffect(() => { vivant.current = true; return () => { vivant.current = false; }; }, []);

    const charger = useCallback(async () => {
      try {
        const x = await operation("lire");
        if (vivant.current) setD(x);
      } catch (e) {
        if (vivant.current) setMessage({ erreur: true, texte: e.message });
      }
    }, []);
    useEffect(() => { charger(); }, [charger]);

    const faire = useCallback(async (mode, args, dire) => {
      setOccupe(true);
      setMessage(null);
      try {
        const r = await operation(mode, args);
        if (r && r.message && (!args || dire) && vivant.current) setMessage({ texte: r.message });
        return true;
      } catch (e) {
        if (vivant.current) setMessage({ erreur: true, texte: e.message });
        return false;
      } finally {
        await charger();
        if (vivant.current) setOccupe(false);
      }
    }, [charger]);

    // Traductions en attente : on va les chercher toutes les dix secondes tant que la page est ouverte.
    const attente = d ? d.en_attente : 0;
    useEffect(() => {
      if (!attente) return undefined;
      let arret = false, minuteur;
      const tour = async () => {
        try {
          const r = await operation("relever");
          if (!arret && r.reste !== attente) { await charger(); return; }
        } catch (e) {
          if (!arret) setMessage({ erreur: true, texte: e.message });
        }
        if (!arret) minuteur = setTimeout(tour, 10000);
      };
      minuteur = setTimeout(tour, 3000);
      return () => { arret = true; clearTimeout(minuteur); };
    }, [attente, charger]);

    const calculer = async () => {
      setMessage(null);
      try {
        const r = await graphql("mutation T($p: ID!, $t: String) { runPluginTask(plugin_id: $p, task_name: $t) }", { p: ID, t: TACHE });
        setTravail({ id: r.runPluginTask, progress: 0 });
      } catch (e) {
        setMessage({ erreur: true, texte: e.message });
      }
    };
    useEffect(() => {
      if (!travail) return undefined;
      const minuteur = setTimeout(async () => {
        let j = null;
        try {
          j = (await graphql("query J($i: ID!) { findJob(input: {id: $i}) { status progress error } }", { i: travail.id })).findJob;
        } catch (e) { /* Stash occupé : on réessaie */ if (vivant.current) setTravail(Object.assign({}, travail)); return; }
        if (!vivant.current) return;
        if (j && ["READY", "RUNNING", "STOPPING"].includes(j.status)) { setTravail({ id: travail.id, status: j.status, progress: j.progress }); return; }
        setTravail(null);
        if (j && j.status !== "FINISHED") setMessage({ erreur: true, texte: `Calcul interrompu${j.error ? ` : ${j.error}` : ""}. Le journal de Stash dit pourquoi.` });
        charger();
      }, 1500);
      return () => clearTimeout(minuteur);
    }, [travail, charger]);

    const avance = travail ? Math.round(100 * Math.max(0, travail.progress || 0)) : 0;
    return h("div", { className: "gen-page container-fluid" },
      h("header", { className: "gen-entete" }, h("h2", null, "Générique"),
        h("p", null, d ? `Version ${d.version}. ${d.resume ? `Dernier calcul : ${date(d.resume.date)}.` : "Aucun calcul."} ` : "Chargement…"),
        h("button", { className: "btn btn-primary", disabled: !!travail, onClick: calculer }, travail ? "Calcul en cours…" : "Calculer")),
      travail ? h("div", { className: "progress gen-avance", role: "progressbar", "aria-valuenow": avance, "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Calcul" },
        h("div", { className: "progress-bar", style: { width: `${Math.max(3, avance)}%` } }, travail.status === "READY" ? "en file" : `${avance} %`)) : null,
      d && !travail && d.calcul && d.calcul.etat === "erreur" ? h("div", { className: "alert alert-danger", role: "status" },
        `Le calcul du ${date(d.calcul.date)} a échoué : ${d.calcul.erreur}. Les chiffres affichés sont ceux d'avant.`) : null,
      message ? h("div", { className: `alert ${message.erreur ? "alert-danger" : "alert-success"}`, role: "status" }, message.texte) : null,
      attente ? h("p", { className: "gen-note", role: "status" }, `${pluriel(attente, "demande")} en attente du PC. Tu peux fermer la page : elles continuent.`) : null,
      d ? h(React.Fragment, null,
        h("ul", { className: "nav nav-tabs", role: "tablist" }, [["mesures", "Mesures"], ["lexique", "Lexique des tags"], ["tags", "Tags"]].map(([k, nom]) =>
          h("li", { key: k, className: "nav-item", role: "presentation" }, h("button", { type: "button", role: "tab", "aria-selected": onglet === k, className: `nav-link ${onglet === k ? "active" : ""}`, onClick: () => setOnglet(k) }, nom)))),
        h("div", { className: "gen-corps", role: "tabpanel" },
          onglet === "mesures" ? h(Mesures, { resume: d.resume, exemples: d.exemples || [] })
            : onglet === "tags" ? h(Tags)
            : h(Lexique, { lignes: d.lexique, categories: d.categories, occupe, lancer: faire, enregistrer: (lignes) => faire("lexique_enregistrer", { lignes: JSON.stringify(lignes) }), coller: (texte) => faire("lexique_coller", { texte }, true) }))) : null);
  }

  PluginApi.register.route(ROUTE, Page);
  PluginApi.patch.before("MainNavBar.UtilityItems", function (props) {
    return [{ children: h(React.Fragment, null, props.children,
      h(NavLink, { className: "nav-utility", exact: true, to: ROUTE },
        h("button", { className: "btn minimal d-flex align-items-center h-100 btn-primary", title: "Générique" },
          h("svg", { viewBox: "0 0 24 24", width: 18, height: 18, fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", "aria-hidden": "true" },
            h("rect", { x: 3, y: 4, width: 18, height: 16, rx: 2 }), h("path", { d: "M8 9h8M6.5 12.5h11M9 16h6" }))))) }];
  });
})();
