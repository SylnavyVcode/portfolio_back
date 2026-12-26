Un site lent fait partir les visiteurs avant même qu'ils aient lu une ligne. Bonne nouvelle : les plus gros ralentissements viennent souvent de quelques causes simples, et chacune se mesure.

Cet article suit trois corrections faites sur ce portfolio. Les chiffres viennent de mes mesures en local, sur un seul ordinateur : retenez surtout la méthode, pas les valeurs exactes.

# Mesurer avant de corriger

Google suit trois indicateurs, appelés Core Web Vitals :

- **LCP** : le temps avant l'affichage du plus grand élément visible. L'objectif est de 2,5 secondes ou moins.
- **CLS** : la quantité de contenu qui saute pendant le chargement. L'objectif est de 0,1 ou moins.
- **INP** : le temps de réaction après un clic ou une touche. L'objectif est de 200 millisecondes ou moins.

Ouvrez votre page dans Chrome, puis les outils de développement avec F12. L'onglet Lighthouse donne un premier bilan. Notez les chiffres avant de toucher au code, sinon vous ne saurez pas ce qui a servi.

# Correction 1 : le poids des images

Une image d'article pesait 10,3 Mo et mesurait 6016 × 4016 pixels. Elle s'affichait dans une carte de quelques centaines de pixels. Le visiteur téléchargeait donc des millions de points qu'il ne voyait jamais.

Une seule commande suffit pour la réduire et la convertir en WebP :

```bash
cwebp -q 80 -resize 1200 0 photo.jpg -o photo.webp
```

Résultat : 55 Ko, soit environ 187 fois moins, sans différence visible à cette taille d'affichage. L'option `-resize 1200 0` fixe la largeur à 1200 pixels et calcule la hauteur toute seule.

Ensuite, précisez toujours les dimensions dans la page :

```html
<img
  src="/images/photo.webp"
  width="1200"
  height="801"
  alt="Ordinateur affichant un script Python"
  loading="lazy"
/>
```

`width` et `height` permettent au navigateur de réserver la place avant l'arrivée de l'image. `loading="lazy"` attend que le visiteur s'en approche. Ne mettez pas ce dernier réglage sur la grande image du haut de page : elle doit arriver le plus tôt possible.

# Correction 2 : la page qui saute

Le CLS du portfolio était de 0,53, soit cinq fois la limite conseillée. Pour trouver le coupable, collez ce code dans la console du navigateur :

```js
let total = 0;
new PerformanceObserver((liste) => {
  for (const decalage of liste.getEntries()) {
    if (decalage.hadRecentInput) continue;
    total += decalage.value;
    console.log(total.toFixed(3), decalage.sources.map((s) => s.node));
  }
}).observe({ type: "layout-shift", buffered: true });
```

Il affiche les éléments qui ont bougé. Ici, tout venait de l'écran d'attente. Il occupait 40 % de la hauteur, donc le pied de page était visible en dessous. Quand la vraie page arrivait, le pied de page était poussé d'un coup vers le bas.

La correction tient en une ligne :

```css
.ecran-attente {
  min-height: 100vh; /* avant : 40vh */
}
```

L'attente remplit maintenant l'écran, et le pied de page ne se voit plus. Le CLS est passé sous 0,01.

# Correction 3 : la grande image du haut

Dans un site construit avec React, le navigateur découvre souvent l'image principale tard : il doit d'abord charger le JavaScript, qui crée ensuite la page. On peut l'annoncer dès le début du document :

```html
<link rel="preload" as="image" href="/portrait.webp" fetchpriority="high" />
```

Réservez cette ligne à une seule image, sur la page concernée. Si tout est prioritaire, plus rien ne l'est.

Autre piège : une image qui apparaît en fondu n'est pas comptée comme affichée tant qu'elle est transparente. Pour l'élément principal, préférez une animation de position et gardez l'opacité à 100 %.

# Vérifier que rien n'est cassé

1. **Mesurez de nouveau**, dans les mêmes conditions que la première fois.
2. **Testez sur un vrai téléphone**, avec une connexion mobile.
3. **Regardez les images de près** : une compression trop forte se voit sur les visages et les textes.
4. **Changez une chose à la fois.** Sinon, impossible de savoir ce qui a aidé.

# Les fausses bonnes idées

- **Installer une extension « magique »** avant d'avoir regardé le poids des images.
- **Viser 100 sur 100** : un visiteur ne voit pas la différence entre 95 et 100.
- **Ne tester que sur son propre ordinateur**, souvent plus rapide que celui des visiteurs.
- **Oublier la suite** : une seule nouvelle photo de 10 Mo annule tout le travail.

# Par où commencer aujourd'hui

Ouvrez l'onglet Réseau de Chrome, rechargez votre page et triez par taille. Les trois premières lignes vous diront presque toujours quoi faire en premier.

Si votre site utilise React, poursuivez avec [les bonnes pratiques React](/blog/react-best-practices). Et si vous préférez confier ce travail, découvrez [mon service de développement web](/services/fullstack) ou [envoyez-moi l'adresse de votre site](/contact).
