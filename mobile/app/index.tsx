import { Redirect } from 'expo-router';

// Redirect root "/" to the tabs navigator
export default function Index() {
  return <Redirect href="/(tabs)" />;
}
