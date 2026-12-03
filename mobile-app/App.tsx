import { useEffect, useState } from "react";
import {
  AppState,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  SafeAreaView,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as Linking from "expo-linking";
import type { Session } from "@supabase/supabase-js";

import { KnowledgeScreen } from "./KnowledgeScreen";
import { authRedirectUrl, supabase } from "./supabase";

type AuthMode = "signIn" | "signUp" | "resetPassword";

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [authMode, setAuthMode] = useState<AuthMode>("signIn");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authMessage, setAuthMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    const handledAuthUrls = new Set<string>();

    async function handleAuthUrl(incomingUrl: string | null): Promise<void> {
      if (!incomingUrl || handledAuthUrls.has(incomingUrl)) return;
      handledAuthUrls.add(incomingUrl);

      try {
        const parsed = new URL(incomingUrl);
        const query = new URLSearchParams(parsed.search);
        const fragment = new URLSearchParams(parsed.hash.replace(/^#/, ""));
        const getParam = (name: string) => fragment.get(name) ?? query.get(name);
        const errorDescription = getParam("error_description");
        if (errorDescription) {
          throw new Error(errorDescription);
        }

        const type = getParam("type");
        const accessToken = getParam("access_token");
        const refreshToken = getParam("refresh_token");
        const code = getParam("code");

        if (code) {
          const { error } = await supabase.auth.exchangeCodeForSession(code);
          if (error) throw error;
        } else if (accessToken && refreshToken) {
          const { error } = await supabase.auth.setSession({
            access_token: accessToken,
            refresh_token: refreshToken,
          });
          if (error) throw error;
        } else {
          return;
        }

        if (!active) return;
        if (type === "recovery") {
          setPassword("");
          setAuthMessage("");
          setAuthMode("resetPassword");
        } else {
          setAuthMessage("Your email is verified. You can now use Bintu.");
        }
      } catch (error) {
        if (active) setAuthMessage(getErrorMessage(error));
      }
    }

    void supabase.auth.getSession().then(({ data, error }) => {
      if (!active) return;
      if (error) setAuthMessage(error.message);
      setSession(data.session);
      setAuthReady(true);
    }).catch((error: unknown) => {
      if (!active) return;
      setAuthMessage(getErrorMessage(error));
      setAuthReady(true);
    });

    const linkingSubscription = Linking.addEventListener("url", ({ url }) => {
      void handleAuthUrl(url);
    });
    void Linking.getInitialURL()
      .then((url) => handleAuthUrl(url))
      .catch((error: unknown) => {
        if (active) setAuthMessage(getErrorMessage(error));
      });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) return;
      setSession(nextSession);
      setAuthReady(true);
    });
    const appStateSubscription = AppState.addEventListener("change", (state) => {
      if (state === "active") {
        supabase.auth.startAutoRefresh();
      } else {
        supabase.auth.stopAutoRefresh();
      }
    });
    if (AppState.currentState === "active") {
      supabase.auth.startAutoRefresh();
    }

    return () => {
      active = false;
      subscription.unsubscribe();
      linkingSubscription.remove();
      appStateSubscription.remove();
      supabase.auth.stopAutoRefresh();
    };
  }, []);

  async function submitAuth(): Promise<void> {
    setBusy(true);
    setAuthMessage("");
    try {
      if (authMode === "resetPassword") {
        const { error } = await supabase.auth.updateUser({ password });
        if (error) throw error;
        setPassword("");
        setAuthMode("signIn");
        setAuthMessage("Your password has been reset. Sign in with your new password.");
      } else if (authMode === "signUp") {
        const { data, error } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: authRedirectUrl },
        });
        if (error) throw error;
        if (!data.session) {
          setAuthMessage("Check your email to verify your account, then sign in.");
        }
      } else {
        const { error } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (error) throw error;
      }
    } catch (error) {
      setAuthMessage(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function requestPasswordReset(): Promise<void> {
    setAuthMessage("");
    if (!email.trim()) {
      setAuthMessage("Enter your account email address first.");
      return;
    }

    setBusy(true);
    try {
      const { error } = await supabase.auth.resetPasswordForEmail(email.trim(), {
        redirectTo: authRedirectUrl,
      });
      if (error) throw error;
      setAuthMessage(
        "If an account exists for that email, a password reset link has been sent. Open it on this phone with Bintu available.",
      );
    } catch (error) {
      setAuthMessage(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function signOut(): Promise<void> {
    setBusy(true);
    setAuthMessage("");
    try {
      const { error } = await supabase.auth.signOut();
      if (error) throw error;
    } catch (error) {
      setAuthMessage(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  if (!authReady) {
    return (
      <SafeAreaView style={styles.loadingScreen}>
        <StatusBar barStyle="light-content" />
        <ActivityIndicator color="#a78bfa" size="large" />
        <Text style={styles.muted}>Loading Bintu...</Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar barStyle="light-content" />
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={styles.flex}
      >
        <ScrollView
          contentContainerStyle={styles.screen}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.header}>
            <View style={styles.logo}>
              <Text style={styles.logoText}>B</Text>
            </View>
            <View>
              <Text style={styles.brand}>Bintu</Text>
              <Text style={styles.tagline}>Read the web, without the clutter.</Text>
            </View>
          </View>

          {authMode === "resetPassword" ? (
            <View style={styles.card}>
              <Text style={styles.eyebrow}>ACCOUNT SECURITY</Text>
              <Text style={styles.title}>Choose a new password</Text>
              <Text style={styles.muted}>
                Enter a new password for {email || "your account"}.
              </Text>
              <TextInput
                autoCapitalize="none"
                onChangeText={setPassword}
                placeholder="New password"
                placeholderTextColor="#8e8b9a"
                secureTextEntry
                style={styles.input}
                value={password}
              />
              {authMessage ? <Text style={styles.notice}>{authMessage}</Text> : null}
              <Pressable
                accessibilityRole="button"
                disabled={busy}
                onPress={() => void submitAuth()}
                style={({ pressed }) => [
                  styles.primaryButton,
                  (pressed || busy) && styles.buttonPressed,
                ]}
              >
                {busy ? (
                  <ActivityIndicator color="#ffffff" />
                ) : (
                  <Text style={styles.primaryButtonText}>Save new password</Text>
                )}
              </Pressable>
            </View>
          ) : !session ? (
            <View style={styles.card}>
              <Text style={styles.eyebrow}>YOUR READING SPACE</Text>
              <Text style={styles.title}>
                {authMode === "signIn" ? "Welcome back" : "Create your account"}
              </Text>
              <Text style={styles.muted}>
                Sign in to turn a public webpage into clean, readable text.
              </Text>
              <TextInput
                autoCapitalize="none"
                autoComplete="email"
                keyboardType="email-address"
                onChangeText={setEmail}
                placeholder="Email address"
                placeholderTextColor="#8e8b9a"
                style={styles.input}
                value={email}
              />
              <TextInput
                autoCapitalize="none"
                onChangeText={setPassword}
                placeholder="Password"
                placeholderTextColor="#8e8b9a"
                secureTextEntry
                style={styles.input}
                value={password}
              />
              {authMessage ? <Text style={styles.notice}>{authMessage}</Text> : null}
              <Pressable
                accessibilityRole="button"
                disabled={busy}
                onPress={() => void submitAuth()}
                style={({ pressed }) => [
                  styles.primaryButton,
                  (pressed || busy) && styles.buttonPressed,
                ]}
              >
                {busy ? (
                  <ActivityIndicator color="#ffffff" />
                ) : (
                  <Text style={styles.primaryButtonText}>
                    {authMode === "signIn" ? "Sign in" : "Create account"}
                  </Text>
                )}
              </Pressable>
              <Pressable
                accessibilityRole="button"
                disabled={busy}
                onPress={() => void requestPasswordReset()}
              >
                <Text style={styles.switchText}>Forgot your password?</Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                onPress={() => {
                  setAuthMessage("");
                  setAuthMode(authMode === "signIn" ? "signUp" : "signIn");
                }}
              >
                <Text style={styles.switchText}>
                  {authMode === "signIn"
                    ? "New to Bintu? Create an account"
                    : "Already have an account? Sign in"}
                </Text>
              </Pressable>
            </View>
          ) : (
            <KnowledgeScreen
              session={session}
              onSignOut={() => void signOut()}
            />
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { backgroundColor: "#111018", flex: 1 },
  loadingScreen: {
    alignItems: "center",
    backgroundColor: "#111018",
    flex: 1,
    gap: 14,
    justifyContent: "center",
  },
  flex: { flex: 1 },
  screen: { flexGrow: 1, padding: 22, paddingTop: 28 },
  header: { alignItems: "center", flexDirection: "row", gap: 13, marginBottom: 34 },
  logo: {
    alignItems: "center",
    backgroundColor: "#7c3aed",
    borderRadius: 15,
    height: 48,
    justifyContent: "center",
    width: 48,
  },
  logoText: { color: "#ffffff", fontSize: 25, fontWeight: "800" },
  brand: { color: "#faf9ff", fontSize: 21, fontWeight: "700" },
  tagline: { color: "#a7a3b4", fontSize: 12, marginTop: 2 },
  card: {
    backgroundColor: "#1b1924",
    borderColor: "#302c3a",
    borderRadius: 22,
    borderWidth: 1,
    padding: 21,
  },
  eyebrow: { color: "#b49aff", fontSize: 11, fontWeight: "700", letterSpacing: 1.4 },
  title: { color: "#faf9ff", fontSize: 24, fontWeight: "700", marginTop: 14 },
  muted: { color: "#b0acba", fontSize: 14, lineHeight: 21, marginTop: 8 },
  input: {
    backgroundColor: "#111018",
    borderColor: "#393444",
    borderRadius: 12,
    borderWidth: 1,
    color: "#faf9ff",
    fontSize: 15,
    marginTop: 15,
    minHeight: 52,
    paddingHorizontal: 15,
  },
  primaryButton: {
    alignItems: "center",
    backgroundColor: "#7c3aed",
    borderRadius: 12,
    justifyContent: "center",
    marginTop: 16,
    minHeight: 52,
  },
  buttonPressed: { opacity: 0.65 },
  primaryButtonText: { color: "#ffffff", fontSize: 15, fontWeight: "700" },
  switchText: { color: "#c4b5fd", fontSize: 13, marginTop: 20, textAlign: "center" },
  notice: { color: "#f4d28a", fontSize: 13, lineHeight: 19, marginTop: 12 },
  error: { color: "#ff9f9f", fontSize: 13, lineHeight: 19, marginTop: 12 },
});
