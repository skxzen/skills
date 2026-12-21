---
name: design-ui-unique
description: Conçoit et code des sites web uniques (UI/UX, direction artistique, animations, effets 3D WebGL/CSS). À utiliser quand l'utilisateur veut un site, une landing page ou un portfolio qui ne ressemble pas à un template, avec des animations au scroll, des effets 3D (Three.js, cartes inclinables, carrousels 3D, boutons magnétiques) ou une identité visuelle forte. Garantit l'accessibilité (prefers-reduced-motion, focus, fallback sans WebGL) et la performance.
---

# Design UI unique — direction artistique, animations et 3D

Objectif : produire des sites **mémorables**, pas des templates. Chaque site doit avoir une identité visuelle assumée, des interactions qui servent le propos, et rester **accessible et rapide**.

Ce skill s'applique dans cet ordre :
1. Choisir une direction artistique (DA) **avant** d'écrire du code.
2. Construire la base : typo, couleurs, grille.
3. Ajouter le mouvement (animations 2D, scroll).
4. Ajouter la 3D **si la DA la justifie** (niveau choisi à l'étape 1).
5. Vérifier accessibilité, fallbacks et performance (checklist finale).

---

## 1. Direction artistique obligatoire

Avant tout code, écris la DA dans un commentaire en haut du fichier principal :

```html
<!--
  DIRECTION ARTISTIQUE
  Concept      : « éditorial terreux » — atelier de céramique
  Ambiance     : 3 mots → tactile, lent, chaleureux
  Typo         : Fraunces (titres, axe SOFT) + Inter Tight (texte)
  Palette      : argile #B5653A, crème #F2E8DA, encre #1E1A17, accent sauge #8A9A7B
  Grille       : grille cassée, 12 col, éléments qui débordent volontairement
  Texture      : grain papier (SVG feTurbulence, opacité 0.06)
  Mouvement    : lent, easing doux (cubic-bezier(.22,1,.36,1)), rotation type tour de potier
  Niveau 3D    : 2 (objet hero WebGL + effets CSS 3D)
  Élément signature : le bol 3D qui tourne au scroll
-->
```

Règles :
- **Un élément signature** par site : l'interaction dont on se souviendra. Tout le reste le sert.
- La DA découle du **sujet** (métier, produit, personne), jamais d'une tendance générique.
- Si l'utilisateur fournit une référence (site, capture), extrais-en les **principes** (rythme, profondeur, type d'interaction), ne copie ni le code, ni les assets, ni le contenu.

### Directions possibles (à adapter, pas à appliquer telles quelles)
| DA | Typo | Mouvement | 3D adaptée |
|---|---|---|---|
| Éditorial | serif expressive + sans neutre | lent, révélations de texte | objet hero, cartes tilt |
| Brutaliste | mono / grotesque grasse | coupé, instantané, glitch | peu ou pas (CSS 3D brut) |
| Suisse minimaliste | grotesque, une seule graisse | précis, linéaire | aucune ou très subtile |
| Néon / tech | display géométrique | rapide, lumineux | particules, shaders, bloom |
| Organique | serif douce, arrondie | élastique, fluide | blobs, déformations de mesh |
| Rétro / Y2K | display chromée | rebonds, défilements | objets chromés, environnement réfléchissant |

---

## 2. Base visuelle

### Typographie
- 2 familles maximum. Éviter par défaut Inter seule, Roboto, Arial, Poppins sans raison.
- Titres en `clamp()` : `font-size: clamp(2.5rem, 8vw, 7rem);`
- Exploiter les polices variables (axes `wght`, `opsz`, `SOFT`) pour animer la graisse.
- `font-display: swap` et préchargement de la police des titres.

### Couleurs
- Palette en variables CSS, contraste **≥ 4.5:1** pour le texte (3:1 pour les gros titres).
- Une couleur d'accent rare : si elle est partout, elle n'accentue plus rien.
- Prévoir `prefers-color-scheme` seulement si la DA le permet ; sinon, assumer un seul thème.

### Mise en page
- Casser la grille **volontairement** : chevauchements, débordements, asymétrie, grands blancs.
- Mobile d'abord ; la mise en page cassée doit redevenir lisible en une colonne.
- Utiliser CSS Grid nommé et `container queries` pour les composants.

---

## 3. Mouvement (2D et scroll)

Principes :
- Chaque animation a une **raison** : guider, révéler, donner du retour. Pas d'animation décorative en boucle sur le contenu.
- Animer uniquement `transform`, `opacity`, `filter` (avec parcimonie) et `clip-path`. Jamais `width`, `height`, `top`, `left`, `margin`.
- Durées : 150–300 ms pour les micro-interactions, 600–1200 ms pour les révélations.
- Un easing cohérent sur tout le site (variable CSS `--ease`).

### Révélation au scroll (sans librairie)
```js
const io = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (e.isIntersecting) { e.target.classList.add('is-visible'); io.unobserve(e.target); }
  }
}, { threshold: 0.2 });
document.querySelectorAll('[data-reveal]').forEach((el) => io.observe(el));
```

### Progression de scroll réutilisable
Une seule boucle `requestAnimationFrame` qui expose la progression (0 → 1) d'une section, partagée par tous les effets :
```js
function sectionProgress(el) {
  const r = el.getBoundingClientRect();
  const total = r.height + innerHeight;
  return Math.min(1, Math.max(0, (innerHeight - r.top) / total));
}
```
- Les animations CSS liées au scroll (`animation-timeline: view()` / `scroll()`) sont pratiques mais **vérifier la compatibilité navigateurs** et prévoir un fallback JS ou statique.
- GSAP + ScrollTrigger est autorisé pour les séquences complexes ; vérifier la licence en vigueur avant usage commercial.

---

## 4. Effets 3D

### 4.1 Choisir le niveau de 3D (dans la DA)
| Niveau | Contenu | Coût |
|---|---|---|
| 0 | Aucune 3D | — |
| 1 | CSS 3D seul : tilt de cartes, titres qui pivotent, carrousel en anneau | très faible |
| 2 | Niveau 1 + **un** objet WebGL (Three.js) dans le hero | moyen |
| 3 | Scène WebGL plein écran, shaders, particules, post-processing | élevé, à justifier |

Règle : **une seule scène WebGL par page** au maximum. Partager le renderer si plusieurs zones en ont besoin.

### 4.2 Objet 3D hero avec Three.js
Chargement via importmap (pas de build nécessaire). Épingler une version précise.

```html
<script type="importmap">
{ "imports": { "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js" } }
</script>
<canvas id="hero-3d" aria-hidden="true"></canvas>
<img class="hero-fallback" src="bol.webp" alt="Bol en grès émaillé" hidden>
```

```js
import * as THREE from 'three';

const canvas = document.getElementById('hero-3d');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

function webglOK() {
  try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; }
}
if (!webglOK()) {
  canvas.remove();
  document.querySelector('.hero-fallback').hidden = false;
} else {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));   // plafonner le DPR
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  camera.position.set(0, 1.2, 6);

  // Exemple : bol par révolution d'un profil (LatheGeometry)
  const profile = [[0,0],[1.1,0],[1.4,.3],[1.6,1.2],[1.65,1.6],[1.55,1.6],[1.45,1.25],[1.2,.45],[0,.4]]
    .map(([x, y]) => new THREE.Vector2(x, y));
  const mesh = new THREE.Mesh(
    new THREE.LatheGeometry(profile, 96),
    new THREE.MeshStandardMaterial({ color: 0xb5653a, roughness: .7, side: THREE.DoubleSide })
  );
  scene.add(mesh, new THREE.AmbientLight(0xffffff, .6));
  const key = new THREE.DirectionalLight(0xffffff, 1.4); key.position.set(3, 5, 4); scene.add(key);

  // Redimensionnement fiable
  new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = canvas;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  }).observe(canvas);

  // Rotation : scroll + glisser
  let dragY = 0, dragging = false, lastX = 0;
  canvas.addEventListener('pointerdown', (e) => { dragging = true; lastX = e.clientX; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (dragging) { dragY += (e.clientX - lastX) * 0.01; lastX = e.clientX; } });
  canvas.addEventListener('pointerup', () => { dragging = false; });

  // Pause hors écran et onglet caché
  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);

  function frame(t) {
    if (visible && !document.hidden) {
      const scrollRot = reduce ? 0 : scrollY * 0.003;
      mesh.rotation.y = scrollRot + dragY + (reduce ? 0 : t * 0.0002);
      renderer.render(scene, camera);
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
```

Règles WebGL :
- `aria-hidden="true"` sur le canvas décoratif ; l'information doit exister en HTML.
- DPR plafonné à 2 (1.5 sur mobile si la scène est lourde).
- Pause quand le canvas n'est pas visible ou que l'onglet est caché.
- Modèles externes : glTF/GLB compressé (Draco ou Meshopt), < 1 Mo ; textures en KTX2/WebP.
- Libérer la mémoire (`geometry.dispose()`, `material.dispose()`, `renderer.dispose()`) si la scène est retirée (SPA, transitions).
- Le glisser ne doit pas bloquer le scroll tactile : `touch-action: pan-y` sur le canvas.

### 4.3 Cartes inclinables avec reflet (CSS 3D + JS)
```css
.tilt { transform-style: preserve-3d; transition: transform .4s var(--ease); position: relative; }
.tilt::after {             /* reflet */
  content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
  background: radial-gradient(circle at var(--gx, 50%) var(--gy, 50%), rgb(255 255 255 / .35), transparent 55%);
  opacity: 0; transition: opacity .3s;
}
.tilt:hover::after { opacity: 1; }
```
```js
const finePointer = matchMedia('(hover: hover) and (pointer: fine)').matches;
if (finePointer && !reduce) {
  document.querySelectorAll('.tilt').forEach((card) => {
    card.addEventListener('pointermove', (e) => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      card.style.transform = `perspective(900px) rotateX(${(0.5 - y) * 12}deg) rotateY(${(x - 0.5) * 12}deg)`;
      card.style.setProperty('--gx', `${x * 100}%`); card.style.setProperty('--gy', `${y * 100}%`);
    });
    card.addEventListener('pointerleave', () => { card.style.transform = ''; });
  });
}
```
- Inclinaison max ±12° ; au-delà, le texte devient illisible.
- Désactivé sur écran tactile et en mouvement réduit.

### 4.4 Carrousel en anneau 3D piloté par le scroll
```css
.ring-scene { perspective: 1400px; height: 300vh; }          /* hauteur = durée du scroll */
.ring-sticky { position: sticky; top: 0; height: 100vh; display: grid; place-items: center; }
.ring { transform-style: preserve-3d; transform: rotateY(calc(var(--p, 0) * -360deg)); }
.ring > * {
  position: absolute; width: 260px;
  transform: rotateY(calc(var(--i) * 360deg / var(--n))) translateZ(var(--radius, 480px));
  backface-visibility: hidden;
}
```
```js
const scene = document.querySelector('.ring-scene'), ring = scene.querySelector('.ring');
[...ring.children].forEach((el, i, all) => { el.style.setProperty('--i', i); el.style.setProperty('--n', all.length); });
if (!reduce) {
  const loop = () => { ring.style.setProperty('--p', sectionProgress(scene)); requestAnimationFrame(loop); };
  loop();
}
```
- En mouvement réduit ou sous 700 px de large : afficher les éléments en **grille normale** (supprimer `height: 300vh`).
- Les éléments restent focusables dans l'ordre logique ; un élément focus doit être visible (le faire pivoter face à l'utilisateur).

### 4.5 Titres qui pivotent à l'arrivée
```css
.flip-in { display: inline-block; perspective: 800px; }
.flip-in > span {
  display: inline-block; transform-origin: bottom; transform: rotateX(-90deg); opacity: 0;
  transition: transform .9s var(--ease), opacity .9s var(--ease);
  transition-delay: calc(var(--i) * 40ms);
}
.is-visible .flip-in > span { transform: none; opacity: 1; }
```
- Découper le titre en mots ou lettres en JS, **mais** garder le texte complet lisible par les lecteurs d'écran : `aria-label` sur le titre et `aria-hidden="true"` sur les `span`.

### 4.6 Boutons magnétiques
```js
if (finePointer && !reduce) {
  document.querySelectorAll('[data-magnetic]').forEach((btn) => {
    btn.addEventListener('pointermove', (e) => {
      const r = btn.getBoundingClientRect();
      const dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
      btn.style.transform = `translate(${dx * 0.25}px, ${dy * 0.35}px)`;
    });
    btn.addEventListener('pointerleave', () => { btn.style.transform = ''; });
  });
}
```
- Déplacement max ~15 px : le bouton doit rester cliquable là où on l'attend.

### 4.7 Autres effets 3D possibles (niveau 2–3)
- **Parallaxe de profondeur** : couches avec `translateZ` différents dans un conteneur en `perspective`.
- **Particules / champ d'étoiles** : `THREE.Points` avec `BufferGeometry`, < 20 000 points sur mobile.
- **Déformation de mesh au survol** (blob) : shader vertex avec bruit, réservé au niveau 3.
- **Curseur personnalisé 3D** : toujours conserver le curseur natif sur les liens et champs de formulaire.
- **Transitions de page** : View Transitions API si supportée, sinon fondu simple.

---

## 5. Accessibilité (non négociable)

- **`prefers-reduced-motion: reduce`** : plus de rotation automatique, de parallaxe, de tilt ni de carrousel animé ; les contenus s'affichent directement dans leur état final.
```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important;
    transition-duration: .01ms !important; scroll-behavior: auto !important; }
}
```
- **Fallback sans WebGL** : image fixe avec `alt` pertinent à la place de la scène.
- **Tactile** (`pointer: coarse`) : pas d'effets dépendant du survol ; aucune info accessible uniquement au survol.
- Focus visible partout (`:focus-visible`), jamais de `outline: none` sans remplacement.
- Lien d'évitement « Aller au contenu ».
- Rien ne clignote plus de 3 fois par seconde.
- Toute animation qui dure plus de 5 s (boucle, défilement auto) doit pouvoir être mise en pause.
- Référentiel : RGAA 4.1 / WCAG 2.2 niveau AA.

---

## 6. Performance

Budget cible (mobile milieu de gamme, 4G) :
- LCP < 2,5 s, CLS < 0,1, INP < 200 ms.
- JS total < 200 Ko compressé hors Three.js ; Three.js chargé **après** le contenu (`type="module"`, ou import dynamique quand le hero est visible).
- 60 fps visés ; si les fps chutent, réduire le DPR puis la complexité de la scène.
- `will-change` uniquement pendant l'animation, jamais globalement.
- Images en AVIF/WebP avec `width`/`height` pour éviter les sauts de mise en page.
- Pas d'écouteur `scroll` lourd : lire `scrollY` dans une seule boucle rAF ou utiliser IntersectionObserver.

---

## 7. Anti-patterns (à refuser)

- Gradient violet-bleu + cartes arrondies + emoji : le « look IA générique ».
- Copier le code, les modèles 3D ou les textes d'un site de référence.
- Plusieurs canvas WebGL sur la même page.
- Scroll-jacking qui bloque ou ralentit le défilement natif.
- Écran de chargement de plusieurs secondes pour une animation d'intro.
- 3D qui cache le contenu principal ou le rend illisible.
- Effets de survol sur mobile, informations uniquement dans la scène 3D.
- Animations sans prise en compte de `prefers-reduced-motion`.

---

## 8. Checklist finale

- [ ] DA écrite en commentaire, avec niveau 3D et élément signature.
- [ ] Typo, palette et grille cohérentes avec la DA ; contrastes vérifiés.
- [ ] Animations limitées à `transform` / `opacity` / `clip-path`.
- [ ] Une seule scène WebGL, DPR plafonné, pause hors écran.
- [ ] Fallback image si WebGL indisponible.
- [ ] Mouvement réduit : tout s'affiche sans animation.
- [ ] Tactile : tilt et magnétisme désactivés, carrousel en grille.
- [ ] Focus visible, lien d'évitement, textes découpés lisibles par lecteur d'écran.
- [ ] Testé sur Chrome, Firefox, Safari (desktop + mobile).
- [ ] Lighthouse : performance ≥ 85, accessibilité ≥ 95.
- [ ] Licences vérifiées (polices, GSAP, modèles 3D, images).