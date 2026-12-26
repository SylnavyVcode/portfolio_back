A slow site loses visitors before they have read a single line. The good news: the biggest slowdowns often come from a few simple causes, and each one can be measured.

This article follows three fixes made on this portfolio. The figures come from my own local measurements, on one computer: remember the method rather than the exact values.

# Measure before you fix

Google tracks three indicators, called Core Web Vitals:

- **LCP**: the time before the largest visible element appears. The target is 2.5 seconds or less.
- **CLS**: how much content jumps around while the page loads. The target is 0.1 or less.
- **INP**: the reaction time after a click or a key press. The target is 200 milliseconds or less.

Open your page in Chrome, then the developer tools with F12. The Lighthouse tab gives a first report. Write the figures down before touching the code, otherwise you will not know what helped.

# Fix 1: image weight

One article image weighed 10.3 MB and measured 6016 × 4016 pixels. It was displayed in a card a few hundred pixels wide. Visitors were downloading millions of dots they never saw.

One command is enough to resize it and convert it to WebP:

```bash
cwebp -q 80 -resize 1200 0 photo.jpg -o photo.webp
```

Result: 55 KB, about 187 times less, with no visible difference at this display size. The `-resize 1200 0` option sets the width to 1200 pixels and works out the height by itself.

Then always state the dimensions in the page:

```html
<img
  src="/images/photo.webp"
  width="1200"
  height="801"
  alt="Computer showing a Python script"
  loading="lazy"
/>
```

`width` and `height` let the browser reserve the space before the image arrives. `loading="lazy"` waits until the visitor gets close to it. Do not use that last setting on the large image at the top of the page: it must arrive as early as possible.

# Fix 2: the page that jumps

The portfolio's CLS was 0.53, five times the recommended limit. To find the culprit, paste this code into the browser console:

```js
let total = 0;
new PerformanceObserver((list) => {
  for (const shift of list.getEntries()) {
    if (shift.hadRecentInput) continue;
    total += shift.value;
    console.log(total.toFixed(3), shift.sources.map((s) => s.node));
  }
}).observe({ type: "layout-shift", buffered: true });
```

It lists the elements that moved. Here, everything came from the loading screen. It filled 40% of the height, so the footer was visible below it. When the real page arrived, the footer was suddenly pushed down.

The fix is a single line:

```css
.loading-screen {
  min-height: 100vh; /* before: 40vh */
}
```

The loading screen now fills the window, and the footer is out of sight. CLS dropped below 0.01.

# Fix 3: the large image at the top

In a site built with React, the browser often discovers the main image late: it must first load the JavaScript, which then creates the page. You can announce the image at the very start of the document:

```html
<link rel="preload" as="image" href="/portrait.webp" fetchpriority="high" />
```

Keep this line for a single image, on the page that needs it. If everything is a priority, nothing is.

Another trap: an image that fades in does not count as displayed while it is transparent. For the main element, animate its position instead and keep opacity at 100%.

# Check that nothing broke

1. **Measure again**, in the same conditions as the first time.
2. **Test on a real phone**, with a mobile connection.
3. **Look closely at the images**: heavy compression shows on faces and text.
4. **Change one thing at a time.** Otherwise you cannot tell what helped.

# Ideas that sound good but are not

- **Installing a "magic" plugin** before looking at the weight of your images.
- **Aiming for 100 out of 100**: visitors cannot see the difference between 95 and 100.
- **Testing only on your own computer**, often faster than your visitors' machines.
- **Forgetting what comes next**: one new 10 MB photo cancels all the work.

# Where to start today

Open the Network tab in Chrome, reload your page and sort by size. The first three lines will almost always tell you what to do first.

If your site uses React, continue with [React best practices](/blog/react-best-practices). And if you would rather hand this work over, see [my web development service](/services/fullstack) or [send me your site's address](/contact).
