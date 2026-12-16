// The Dose: Steve Gillespie's Meta (Facebook/Instagram) pixel.
//
// What this is: Steve runs his own ads for The Dose (Jan 29-30 2027) and sent
// his pixel on Dec 13 2026 so his ads can see who looked at the show and who
// bought (Sam, Dec 15 2026: "Steve Gillespie sent a dose pixel").
//
// Where it lives: this file is a copy for the record. The working one is pasted
// into Shopify admin > Settings > Customer events > custom pixel
// "The Dose - Steve's Meta pixel". Shopify has no way to load a custom
// pixel from a file, so a change here has to be pasted there too.
//
// Why a custom pixel and not the theme: theme code cannot run on Shopify's
// checkout, so it could never report a purchase. A custom pixel can, and it
// touches no theme.
//
// What it tells Steve's pixel, and only for The Dose:
//   someone opened The Dose's page        -> PageView + ViewContent
//   someone put Dose tickets in the cart  -> AddToCart
//   someone started checkout with them    -> InitiateCheckout
//   someone bought them                   -> Purchase (Dose tickets only)
// Every other show, the home page, the drink menu: nothing is sent, and
// Facebook's script is not even loaded until one of the four things above
// happens. An order with The Dose and another show reports only the Dose
// tickets and their dollars.
//
// It stops by itself the morning after the last show (Sam, Dec 15 2026: "Let's
// make sure we take Steve's Pixel off of our site after his event is done").
// From then on it sends nothing and loads nothing, even if nobody has removed
// it from Shopify yet.
//
// To use this for another show's pixel: copy it, change the ids and date below.

const PIXEL_ID = '1642833846841189'; // Steve's pixel. Not a secret: every pixel id is public in the page.
const PRODUCT_ID = '7293644177443'; // The Dose in Shopify
const STOP = Date.UTC(2027, 0, 31, 12); // Sun Jan 31 2027, 6 AM Central: the last show is Sat Jan 30

// Shopify hands ids over as "123" or "gid://shopify/Product/123". Keep the number.
const num = (id) => String(id == null ? '' : id).split('/').pop();
const isDose = (product) => Date.now() < STOP && !!product && num(product.id) === PRODUCT_ID;

// Load Facebook's script the first time it is needed, never before.
let loaded = false;
function fb() {
  if (!loaded) {
    loaded = true;
    !(function (f, b, e, v, n, t, s) {
      if (f.fbq) return;
      n = f.fbq = function () {
        n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments);
      };
      if (!f._fbq) f._fbq = n;
      n.push = n;
      n.loaded = !0;
      n.version = '2.0';
      n.queue = [];
      t = b.createElement(e);
      t.async = !0;
      t.src = v;
      s = b.getElementsByTagName(e)[0];
      s.parentNode.insertBefore(t, s);
    })(window, document, 'script', 'https://connect.facebook.net/en_US/fbevents.js');
    // Send only what is asked for below, no automatic button or page scraping.
    fbq('set', 'autoConfig', false, PIXEL_ID);
    fbq('init', PIXEL_ID);
  }
  // trackSingle: only ever Steve's pixel, whatever else is on the page.
  const args = Array.prototype.slice.call(arguments);
  fbq.apply(null, ['trackSingle', PIXEL_ID].concat(args));
}

// A custom pixel runs in a hidden frame that can't see the page's address, so
// Facebook's script would miss the "fbclid" an ad click adds to the link.
// Save it the way Facebook does (the _fbc cookie) so a sale traces to the ad.
function keepAdClick(event) {
  try {
    const search = event.context.document.location.search || '';
    const m = search.match(/[?&]fbclid=([^&#]+)/);
    if (m) browser.cookie.set('_fbc', 'fb.1.' + Date.now() + '.' + m[1]);
  } catch (e) {}
}

const money = (m) => (m && m.amount != null ? Number(m.amount) : 0);

// The Dose lines of a checkout, as Facebook wants them.
function doseLines(checkout) {
  const lines = ((checkout && checkout.lineItems) || []).filter(
    (l) => l.variant && isDose(l.variant.product)
  );
  if (!lines.length) return null;
  let value = 0;
  let tickets = 0;
  const contents = lines.map((l) => {
    const qty = l.quantity || 1;
    const line = l.finalLinePrice ? money(l.finalLinePrice) : money(l.variant.price) * qty;
    value += line;
    tickets += qty;
    return { id: num(l.variant.id), quantity: qty };
  });
  return {
    content_type: 'product',
    content_name: 'The Dose',
    content_ids: contents.map((c) => c.id),
    contents: contents,
    num_items: tickets,
    value: Math.round(value * 100) / 100,
    currency: (checkout.currencyCode || 'USD'),
  };
}

analytics.subscribe('product_viewed', (event) => {
  const v = event.data.productVariant;
  if (!v || !isDose(v.product)) return;
  keepAdClick(event);
  fb('PageView');
  fb('ViewContent', {
    content_type: 'product',
    content_name: 'The Dose',
    content_ids: [num(v.id)],
    value: money(v.price),
    currency: (v.price && v.price.currencyCode) || 'USD',
  });
});

analytics.subscribe('product_added_to_cart', (event) => {
  const line = event.data.cartLine;
  const v = line && line.merchandise;
  if (!v || !isDose(v.product)) return;
  const qty = line.quantity || 1;
  fb('AddToCart', {
    content_type: 'product',
    content_name: 'The Dose',
    content_ids: [num(v.id)],
    contents: [{ id: num(v.id), quantity: qty }],
    value: line.cost && line.cost.totalAmount ? money(line.cost.totalAmount) : money(v.price) * qty,
    currency: (v.price && v.price.currencyCode) || 'USD',
  });
});

analytics.subscribe('checkout_started', (event) => {
  const data = doseLines(event.data.checkout);
  if (data) fb('InitiateCheckout', data);
});

analytics.subscribe('checkout_completed', (event) => {
  const checkout = event.data.checkout;
  const data = doseLines(checkout);
  if (!data) return;
  // The order number as the event's id, so a reloaded thank-you page can't count twice.
  const id = (checkout.order && checkout.order.id) || checkout.token;
  fb('Purchase', data, id ? { eventID: 'dose-' + num(id) } : undefined);
});
