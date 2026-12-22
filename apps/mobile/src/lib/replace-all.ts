import type { Href, useRouter } from 'expo-router';

/** Vai para `href` sem deixar nada para onde voltar. */
export function replaceAll(router: ReturnType<typeof useRouter>, href: Href) {
  if (router.canDismiss()) router.dismissAll();
  router.replace(href);
}
