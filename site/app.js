import { classer, heureConnue, maintenantParis, plusJours } from "./dates.js";
import { chercherCommunes, filtrerSecteur } from "./secteur.js";

const REGION = "ile-de-france";
const INCONNU = "non renseigné";
const $ = (id) => document.getElementById(id);

const h = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const majuscule = (t) => t[0].toUpperCase() + t.slice(1);
const formatDate = (jour, options) => new Date(`${jour.slice(0, 10)}T12:00Z`).toLocaleDateString("fr-FR", { timeZone: "UTC", ...options }).replace(/\b1 (?=\p{L})/u, "1er ");
const dateLongue = (jour) => formatDate(jour, { weekday: "long", day: "numeric", month: "long" });
const dateCourte = (jour) => formatDate(jour, { day: "numeric", month: "short" });
const dateAnnee = (jour) => formatDate(jour, { day: "numeric", month: "long", year: "numeric" });
const heure = (date) => date.slice(11).replace(":", "\u00a0h\u00a0").replace(/\u00a000$/, "").replace(/^0/, "");

function lire(cle, defaut) {
  try { return JSON.parse(localStorage.getItem(cle)) ?? defaut; } catch { return defaut; }
}
function enregistrer(cle, valeur) {
  try { localStorage.setItem(cle, JSON.stringify(valeur)); return true; } catch { return false; }
}
function grouper(liste, cle) {
  const groupes = new Map();
  for (const e of liste) groupes.set(cle(e), [...(groupes.get(cle(e)) ?? []), e]);
  return groupes;
}

let activites = [];
let communes = [];
let region;
let secteur = lire("secteur", null); // { nom, lat, lon, rayon, gps }
let favoris = lire("favoris", {}); // copie complète de chaque activité, au cas où la source la retire
let distances = new Map();
let sources = [];
let parId = new Map();
let parLieu = new Map();
let groupes;
let carte;
let points;

const lieu = (a) => [a.lieu, a.ville].filter(Boolean).join(", ") || `Lieu ${INCONNU}`;
const prix = (a) => (a.prix ? majuscule(a.prix) : `Prix ${INCONNU}`);
const cleLieu = (a) => `${a.lat},${a.lon}`;

function distance(a) {
  const d = distances.get(a.id);
  if (!d) return "";
  const km = d.km < 1 ? "moins de 1" : d.km.toLocaleString("fr-FR", { maximumFractionDigits: d.km < 10 ? 1 : 0 });
  return `, à ${d.approche ? "environ " : ""}${km} km`;
}

function heureDebut([debut, fin]) {
  return debut < maintenantParis() ? `jusqu’à ${heure(fin)}` : heure(debut);
}

function ligne({ activite: a, seance }, quand) {
  const repere = quand ?? (seance && heureConnue(seance) ? heureDebut(seance) : `Horaire ${INCONNU}`);
  return `<li><a class="ligne" href="#fiche/${h(a.id)}">
    <span class="quand${/\d/.test(repere) ? "" : " inconnu"}">${h(repere)}</span>
    <span class="quoi"><strong>${h(a.titre)}</strong><span>${h(lieu(a))}${distance(a)}</span>
    <span class="prix${a.prix === "gratuit" ? " gratuit" : ""}">${h(prix(a))}</span></span></a></li>`;
}

// Chaque section n'est dessinée qu'à son ouverture : 3 000 lignes d'un coup ralentiraient le téléphone.
function section(titre, entrees, quand, ouverte = false) {
  const bloc = document.createElement("details");
  bloc.innerHTML = `<summary><h2>${h(titre)}</h2><span>${entrees.length}<span class="cache"> activité${entrees.length > 1 ? "s" : ""}</span></span></summary>`;
  const remplir = () => {
    if (bloc.open && !bloc.querySelector("ul")) {
      bloc.insertAdjacentHTML("beforeend", entrees.length
        ? `<ul>${entrees.map((e) => ligne(e, quand?.(e))).join("")}</ul>`
        : `<ul></ul><p class="vide">Rien de prévu dans nos sources ce jour-là. Regardez les jours suivants${secteur ? " ou élargissez le rayon" : ""}.</p>`);
    }
  };
  bloc.addEventListener("toggle", remplir);
  bloc.open = ouverte;
  remplir();
  return bloc;
}

function afficherListe(maintenant) {
  const { jours, enCours, plusTard } = groupes;
  const aujourdhui = maintenant.slice(0, 10);
  const nom = (jour) => (jour === aujourdhui ? "Aujourd’hui" : jour === plusJours(aujourdhui, 1) ? "Demain" : majuscule(dateLongue(jour)));
  const sections = jours.map(({ jour, entrees }, i) => section(nom(jour), entrees, null, i === 0));
  if (enCours.length) sections.push(section("En ce moment, horaires à vérifier", enCours, (e) => `jusqu’au ${dateCourte(e.activite.fin)}`));
  for (const [mois, entrees] of grouper(plusTard, (e) => e.debut.slice(0, 7))) {
    const titre = majuscule(formatDate(`${mois}-01`, { month: "long", year: "numeric" }));
    sections.push(section(jours.some((j) => j.jour.startsWith(mois)) ? `Suite de ${titre.toLowerCase()}` : titre, entrees, (e) => dateCourte(e.debut)));
  }
  if (jours.every((j) => !j.entrees.length) && !enCours.length && !plusTard.length) {
    $("liste").innerHTML = "<p class=\"vide\">Aucune activité connue dans ce rayon. Pour l’instant, nos sources couvrent surtout Paris. Élargissez le rayon ou choisissez une autre ville.</p>";
    return;
  }
  $("liste").replaceChildren(...sections);
}

function creerCarte() {
  const { sud, nord, ouest, est } = region.limites;
  carte = L.map("carte", { preferCanvas: true, maxBounds: [[sud - 1, ouest - 1], [nord + 1, est + 1]], minZoom: 8 });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '© les contributeurs d’<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(carte);
  points = L.layerGroup().addTo(carte);
  dessinerPoints();
}

function dessinerPoints() {
  const aujourdhui = new Set(groupes.jours[0].entrees.map((e) => e.activite.id));
  points.clearLayers();
  if (secteur) {
    const centre = L.latLng(secteur.lat, secteur.lon);
    L.circle(centre, { radius: secteur.rayon * 1000, color: "#1f7a55", weight: 3, fill: false, interactive: false }).addTo(points);
    carte.fitBounds(centre.toBounds(secteur.rayon * 2000));
  } else carte.setView([48.8566, 2.3522], 12);
  const marques = [...parLieu].map(([cle, liste]) => ({ cle, liste, jour: liste.some((a) => aujourdhui.has(a.id)) }));
  marques.sort((a, b) => a.jour - b.jour); // aujourd'hui par-dessus
  for (const { cle, liste, jour } of marques) {
    L.circleMarker(cle.split(",").map(Number), {
      radius: Math.min(7 + Math.sqrt(liste.length), 15), weight: 2, fillOpacity: 0.9,
      color: jour ? "#12306e" : "#ffffff", fillColor: jour ? "#ffc933" : "#1b4aa0",
    }).on("click", () => { location.hash = liste.length === 1 ? `fiche/${liste[0].id}` : `lieu/${cle}`; }).addTo(points);
  }
}

function montrer(vue) {
  const surCarte = vue === "carte";
  document.body.classList.toggle("sur-carte", surCarte);
  $("vue-carte").hidden = !surCarte;
  $("pied").hidden = surCarte;
  for (const v of ["liste", "carte", "favoris"]) $(`voir-${v}`).setAttribute("aria-pressed", v === vue);
  $("liste").hidden = vue !== "liste";
  $("favoris").hidden = vue !== "favoris";
  if (vue === "favoris") afficherFavoris();
  if (surCarte && !carte) creerCarte();
}

function afficherFavoris() {
  const liste = Object.keys(favoris).map((id) => parId.get(id)).filter(Boolean).sort((a, b) => prochaine(a).localeCompare(prochaine(b)));
  $("favoris").innerHTML = liste.length
    ? `<h2>Mes favoris</h2><ul>${liste.map(ligneDatee).join("")}</ul><p class="source">Enregistrés sur cet appareil seulement. Une activité terminée quitte la liste.</p>`
    : "<h2>Mes favoris</h2><p>Aucun favori pour le moment. Ouvrez une activité, puis touchez « Ajouter aux favoris ».</p>";
}

function basculerFavori(a, bouton) {
  const avant = favoris;
  const { [a.id]: present, ...autres } = favoris;
  favoris = present ? autres : { ...favoris, [a.id]: a };
  if (!enregistrer("favoris", favoris)) {
    favoris = avant;
    bouton.textContent = "Enregistrement impossible sur cet appareil";
    return;
  }
  bouton.textContent = libelleFavori(a);
  if (!$("favoris").hidden) afficherFavoris();
}
const libelleFavori = (a) => (favoris[a.id] ? "♥ Retirer des favoris" : "♡ Ajouter aux favoris");

const champ = (nom, valeur) => `<div><dt>${nom}</dt><dd${valeur ? "" : ' class="inconnu"'}>${valeur || INCONNU}</dd></div>`;
const lienExterne = (url, texte, classe = "") => `<a class="${classe}" href="${h(url)}" target="_blank" rel="noopener">${texte}</a>`;

function horaires(a, maintenant) {
  const seances = a.seances.filter((s) => s[1] >= maintenant && heureConnue(s));
  if (!seances.length) return null;
  const lignes = seances.slice(0, 5).map(([debut, fin]) => `<li>${h(majuscule(dateLongue(debut)))}, ${heure(debut)}${fin > debut ? ` à ${heure(fin)}` : ""}</li>`);
  return `<ul>${lignes.join("")}</ul>${seances.length > 5 ? "D’autres séances suivent." : ""}`;
}

function contenuFiche(a) {
  const source = sources.find((s) => s.id === a.source);
  const memeJour = a.debut.slice(0, 10) === a.fin.slice(0, 10);
  const dates = memeJour ? `Le ${dateAnnee(a.debut)}` : `Du ${dateAnnee(a.debut)} au ${dateAnnee(a.fin)}`;
  const adresse = [a.lieu, a.adresse, [a.cp, a.ville].filter(Boolean).join(" ")].filter(Boolean).map(h).join("<br>");
  const officiel = a.lien ?? a.lien_source;
  return `<h2 id="fiche-titre">${h(a.titre)}</h2>
    <p class="description">${a.description ? h(a.description) : `Description ${INCONNU}e`}</p>
    ${a.retiree ? "<p><strong>La source ne publie plus cette activité : elle est peut-être annulée.</strong></p>" : ""}
    <button type="button" id="favori">${libelleFavori(a)}</button>
    <dl>
      ${champ("Dates", h(dates))}
      ${champ("Horaires", horaires(a, maintenantParis()))}
      ${champ("Prix", a.prix && [h(majuscule(a.prix)), a.prix_detail ? h(a.prix_detail) : a.prix === "gratuit" ? "" : `Tarif ${INCONNU}`].filter(Boolean).join("<br>"))}
      ${champ("Adresse", adresse && adresse + (a.lat === null ? "<br><em>Position imprécise : absente de la carte.</em>" : ""))}
      ${champ("Public", a.public && h(a.public))}
      ${champ("Thèmes", a.tags.length && h(a.tags.join(", ")))}
    </dl>
    ${officiel ? lienExterne(officiel, "Ouvrir le site officiel", "action") : ""}
    <p class="source">Source : ${lienExterne(a.lien_source ?? source.page, h(source.nom))}. Vérifiez les informations avant de vous déplacer.</p>`;
}

function contenuLieu(liste) {
  const triees = [...liste].sort((a, b) => prochaine(a).localeCompare(prochaine(b)));
  return `<h2 id="fiche-titre">${h(lieu(liste[0]))}</h2><p>${liste.length} activités à cette adresse</p>
    <ul>${triees.map(ligneDatee).join("")}</ul>`;
}
const ligneDatee = (a) => ligne({ activite: a }, enCoursSansHoraire(a) ? `jusqu’au ${dateCourte(a.fin)}` : dateCourte(prochaine(a)));
const prochaine = (a) => a.seances.find((s) => s[1] >= maintenantParis())?.[0] ?? a.debut;
const enCoursSansHoraire = (a) => !a.seances.length && a.debut <= maintenantParis();

// L'adresse (#fiche/… ou #lieu/…) décide de ce qui est ouvert : le bouton retour du téléphone marche donc.
function suivreAdresse() {
  const [type, cle] = decodeURIComponent(location.hash.slice(1)).split("/");
  const activite = type === "fiche" && parId.get(cle);
  const liste = type === "lieu" && parLieu.get(cle);
  if (!activite && !liste) return $("fiche").close();
  $("fiche-contenu").innerHTML = activite ? contenuFiche(activite) : contenuLieu(liste);
  if (activite) $("favori").onclick = (e) => basculerFavori(activite, e.target);
  if (!$("fiche").open) $("fiche").showModal();
  $("fiche").scrollTop = 0;
}

function afficherSources() {
  $("sources").innerHTML = `<h2>D’où viennent les activités</h2><ul>${sources.map((s) =>
    `<li>${lienExterne(s.page, h(s.nom))}, licence ${lienExterne(s.licence_url, h(s.licence))}. Import : ${s.maj ? h(`${dateAnnee(s.maj)} à ${heure(s.maj)}`) : INCONNU}.</li>`).join("")}</ul>
    <p>Les données ont été triées et nettoyées. <a href="donnees/${REGION}.json">Télécharger les données</a> (licence ODbL). Communes : ${lienExterne("https://geo.api.gouv.fr", "geo.api.gouv.fr")}, Licence Ouverte 2.0.</p>`;
}

// Applique le secteur choisi à la liste et à la carte.
function rafraichir() {
  const maintenant = maintenantParis();
  const resultat = filtrerSecteur(activites, secteur, communes);
  distances = resultat.distances;
  parLieu = grouper(resultat.gardees.filter((a) => a.lat !== null), cleLieu);
  groupes = classer(resultat.gardees, maintenant);
  const n = resultat.gardees.length;
  const phrases = [`${n.toLocaleString("fr-FR")} activité${n > 1 ? "s" : ""}`];
  if (resultat.insituables) phrases.push(`${resultat.insituables} sans adresse exploitable, visibles dans « Toute la région »`);
  $("etat").textContent = phrases.join(". ") + ageDonnees(maintenant);
  $("ouvrir-secteur").textContent = secteur ? `${secteur.rayon} km autour de ${secteur.nom}` : `Toute la région ${region.nom}`;
  afficherListe(maintenant);
  if (carte) dessinerPoints();
}

function ageDonnees(maintenant) {
  const maj = sources.map((s) => s.maj ?? "").sort()[0];
  return maj && maj.slice(0, 10) >= plusJours(maintenant.slice(0, 10), -2) ? "" : ". Données anciennes : vérifiez avant de vous déplacer.";
}

function choisirSecteur(nouveau) {
  secteur = nouveau;
  enregistrer("secteur", secteur);
  rafraichir();
}

function localiser() {
  return new Promise((ok, echec) => {
    if (!navigator.geolocation) echec(new Error("indisponible"));
    else navigator.geolocation.getCurrentPosition((p) => ok({ lat: p.coords.latitude, lon: p.coords.longitude }), echec, { timeout: 15000, maximumAge: 300000 });
  });
}

async function secteurPosition() {
  $("secteur-message").textContent = "Recherche de votre position…";
  try {
    const p = await localiser();
    const { sud, nord, ouest, est } = region.limites;
    if (p.lat < sud || p.lat > nord || p.lon < ouest || p.lon > est) {
      $("secteur-message").textContent = `Vous êtes hors de la zone couverte (${region.nom}). Choisissez une ville.`;
    } else {
      choisirSecteur({ ...p, nom: "ma position", rayon: Number($("rayon").value), gps: true });
      $("secteur").close();
    }
  } catch (erreur) {
    $("secteur-message").textContent = erreur.code === 1
      ? "Position refusée. Autorisez-la dans les réglages du navigateur, ou tapez une ville."
      : "Position introuvable. Tapez une ville ou un code postal.";
  }
}

function proposerCommunes() {
  const saisie = $("commune").value;
  const trouvees = chercherCommunes(communes, saisie);
  $("communes").replaceChildren(...trouvees.map((c) => {
    const bouton = document.createElement("button");
    bouton.type = "button";
    bouton.textContent = c.cp.length === 1 ? `${c.nom} (${c.cp[0]})` : c.nom;
    bouton.onclick = () => {
      choisirSecteur({ nom: c.nom, lat: c.lat, lon: c.lon, rayon: Number($("rayon").value) });
      $("secteur").close();
    };
    const li = document.createElement("li");
    li.append(bouton);
    return li;
  }));
  $("secteur-message").textContent = saisie.trim().length > 1 && !trouvees.length ? `Aucune commune trouvée en ${region.nom}.` : "";
}

function ouvrirSecteur() {
  $("commune").value = "";
  proposerCommunes();
  if (secteur) $("rayon").value = secteur.rayon;
  $("secteur").showModal();
}

async function charger(chemin) {
  const reponse = await fetch(chemin);
  if (!reponse.ok) throw new Error(`${chemin} : HTTP ${reponse.status}`);
  return reponse.json();
}

async function demarrer() {
  const [donnees, listeCommunes] = await Promise.all([charger(`donnees/${REGION}.json`), charger(`communes/${REGION}.json`)]);
  communes = listeCommunes;
  region = donnees.region;
  const maintenant = maintenantParis();
  sources = donnees.sources;
  activites = donnees.activites.filter((a) => a.fin >= maintenant);
  parId = new Map(activites.map((a) => [a.id, a]));
  for (const a of Object.values(favoris)) {
    if (a.fin >= maintenant && !parId.has(a.id)) parId.set(a.id, { ...a, retiree: true });
  }
  rafraichir();
  $("ouvrir-secteur").disabled = false;
  afficherSources();
  suivreAdresse();
  if (secteur?.gps) localiser().then((p) => choisirSecteur({ ...secteur, ...p }), () => {}); // sinon, dernière position connue
}

$("voir-liste").onclick = () => montrer("liste");
$("voir-carte").onclick = () => groupes && montrer("carte");
$("voir-favoris").onclick = () => groupes && montrer("favoris");
for (const d of document.querySelectorAll("dialog")) {
  d.querySelector(".fermer").onclick = () => d.close();
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
}
$("ouvrir-secteur").onclick = ouvrirSecteur;
$("ma-position").onclick = secteurPosition;
$("commune").oninput = proposerCommunes;
$("commune").onkeydown = (e) => {
  if (e.key !== "Enter") return;
  e.preventDefault(); // sinon la touche Entrée rouvre aussitôt le panneau
  $("communes").querySelector("button")?.click();
};
$("rayon").onchange = () => {
  if (!secteur) return;
  choisirSecteur({ ...secteur, rayon: Number($("rayon").value) });
  $("secteur-message").textContent = $("ouvrir-secteur").textContent;
};
$("toute-region").onclick = () => { choisirSecteur(null); $("secteur").close(); };
$("fiche").onclose = () => { if (location.hash) history.pushState(null, "", location.pathname + location.search); };
addEventListener("hashchange", suivreAdresse);
addEventListener("popstate", suivreAdresse);

// Application restée ouverte depuis la veille : on recharge les activités du jour.
const jourOuverture = maintenantParis().slice(0, 10);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && maintenantParis().slice(0, 10) !== jourOuverture) location.reload();
});

$("installer").hidden = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  $("aide-installer").hidden = true;
  $("bouton-installer").hidden = false;
  $("bouton-installer").onclick = () => e.prompt();
});
addEventListener("appinstalled", () => { $("installer").hidden = true; });
navigator.serviceWorker?.register("sw.js").catch(console.error);

demarrer().catch((erreur) => {
  console.error(erreur);
  $("etat").textContent = "Les activités n’ont pas pu être chargées. Vérifiez votre connexion, puis rechargez la page.";
});
