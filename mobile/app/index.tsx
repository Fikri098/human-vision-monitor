import React, { useEffect } from "react";
import { ActivityIndicator, StyleSheet, View } from "react-native";
import { useRouter } from "expo-router";

import { useAuth } from "../src/auth/AuthContext";
import { colors } from "../src/theme";

export default function IndexScreen() {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "signedIn") router.replace("/(tabs)/monitor");
    else if (status === "signedOut") router.replace("/login");
  }, [status, router]);

  return (
    <View style={styles.latar}>
      <ActivityIndicator size="large" color={colors.accent} />
    </View>
  );
}

const styles = StyleSheet.create({ latar: { alignItems: "center", flex: 1, justifyContent: "center" } });
