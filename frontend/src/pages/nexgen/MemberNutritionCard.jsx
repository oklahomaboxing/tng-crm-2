import React, { useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  Container,
  Stack,
  Typography,
} from "@mui/material";
import NexGenShopping from "./NexGenShopping";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const STOREFRONT = "https://nexgen.herbalife.com/en-us/u";

export default function MemberNutritionCard({ token }) {
  const [open, setOpen] = useState(false);
  const enabled = import.meta.env.VITE_NEXGEN_SHOPPING_ENABLED === "true";
  function recordClick() {
    if (!enabled) return;
    // Navigation must work even if optional analytics are unavailable.
    fetch(`${API}/api/nexgen/storefront-click`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      keepalive: true,
    }).catch(() => {});
  }
  return (
    <Container maxWidth="lg" sx={{ mt: 3 }}>
      <Card variant="outlined" sx={{ borderRadius: 3 }}>
        <CardContent>
          <Typography variant="h6" fontWeight={900}>
            NexGen Nutrition
          </Typography>
          <Typography color="text.secondary" sx={{ my: 1 }}>
            Create an optional personalized shopping list or browse our official
            Herbalife store.
          </Typography>
          <Stack direction={{ xs: "column", sm: "row" }} gap={1}>
            {enabled && (
              <Button
                variant="contained"
                onClick={() => setOpen((value) => !value)}
              >
                {open ? "Close nutrition list" : "Generate my nutrition list"}
              </Button>
            )}
            <Button
              variant="outlined"
              component="a"
              href={STOREFRONT}
              onClick={recordClick}
              target="_blank"
              rel="noopener noreferrer"
            >
              Shop NexGen Herbalife ↗
            </Button>
          </Stack>
          <Typography variant="caption" display="block" sx={{ mt: 1 }}>
            NexGen is an Herbalife independent distributor and may earn
            compensation. Store opens in a new tab; select items and complete
            checkout there. No cart is transferred.
          </Typography>
        </CardContent>
      </Card>
      {open && (
        <Box sx={{ mt: 3 }}>
          <NexGenShopping token={token} />
        </Box>
      )}
    </Container>
  );
}
