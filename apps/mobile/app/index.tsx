import { Redirect } from 'expo-router';

// Provisório: ainda não há perfil salvo, então sempre começa pelo onboarding.
export default function Index() {
  return <Redirect href="/onboarding" />;
}
