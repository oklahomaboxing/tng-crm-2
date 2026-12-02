import React, { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export default function MemberVideoLibrary({ memberId = null, token = null }) {
  const [videos, setVideos] = useState([]),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true),
    [search, setSearch] = useState(""),
    [category, setCategory] = useState("all"),
    [playing, setPlaying] = useState(null),
    [revision, setRevision] = useState(0);
  useEffect(() => {
    let alive = true;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setVideos([]);
    setPlaying(null);
    fetch(
      `${API}/api/member/${memberId ? `admin/${memberId}/videos` : "me/videos"}`,
      {
        headers: {
          Authorization: `Bearer ${token || localStorage.getItem("token")}`,
        },
        signal: controller.signal,
      },
    )
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok)
          throw Error(
            typeof data.detail === "string"
              ? data.detail
              : "Could not load the video library",
          );
        if (alive)
          setVideos(
            (data.videos || []).filter((v) =>
              /^[A-Za-z0-9_-]{11}$/.test(v.youtube_video_id),
            ),
          );
      })
      .catch((e) => {
        if (alive && e.name !== "AbortError") setError(e.message);
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
      controller.abort();
    };
  }, [memberId, token, revision]);
  const categories = [
    ...new Set(videos.map((v) => v.category).filter(Boolean)),
  ];
  const shown = useMemo(
    () =>
      videos.filter(
        (v) =>
          (category === "all" || v.category === category) &&
          [v.title, v.fighter_names, v.event_name, v.category]
            .join(" ")
            .toLowerCase()
            .includes(search.toLowerCase()),
      ),
    [videos, search, category],
  );
  return (
    <Card id="member-video-library" variant="outlined" sx={{ borderRadius: 3 }}>
      <CardContent>
        <Stack
          direction="row"
          alignItems="center"
          justifyContent="space-between"
          gap={1}
        >
          <Typography variant="h5" fontWeight={900}>
            TNG Video Library
          </Typography>
          <Button onClick={() => setRevision((v) => v + 1)}>Refresh</Button>
        </Stack>
        <Typography color="text.secondary" sx={{ my: 1 }}>
          The shared, approved library from fighter profiles—training, fights
          and TNG events. Private fighter uploads are not included.
        </Typography>
        <Stack direction={{ xs: "column", sm: "row" }} gap={2} sx={{ my: 2 }}>
          <TextField
            fullWidth
            size="small"
            label="Search videos or fighters"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <TextField
            select
            size="small"
            label="Video category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            sx={{ minWidth: 170 }}
          >
            <MenuItem value="all">All categories</MenuItem>
            {categories.map((c) => (
              <MenuItem key={c} value={c}>
                {c}
              </MenuItem>
            ))}
          </TextField>
        </Stack>
        {error && <Alert severity="error">{error}</Alert>}
        {loading && (
          <Typography role="status">Loading approved videos…</Typography>
        )}
        {!loading && !error && !shown.length && (
          <Typography color="text.secondary">
            {videos.length
              ? "No videos match your filters."
              : "No approved videos are available yet."}
          </Typography>
        )}
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr",
              sm: "repeat(2,minmax(0,1fr))",
              lg: "repeat(3,minmax(0,1fr))",
            },
            gap: 2,
          }}
        >
          {shown.map((v) => (
            <Card key={v.id} variant="outlined" sx={{ minWidth: 0 }}>
              <Box
                sx={{
                  aspectRatio: "16/9",
                  bgcolor: "#111",
                  position: "relative",
                }}
              >
                {playing === v.id ? (
                  <iframe
                    src={`https://www.youtube-nocookie.com/embed/${v.youtube_video_id}`}
                    title={v.title || "TNG Boxing video"}
                    loading="lazy"
                    referrerPolicy="strict-origin-when-cross-origin"
                    allow="encrypted-media; picture-in-picture; fullscreen"
                    allowFullScreen
                    style={{
                      width: "100%",
                      height: "100%",
                      border: 0,
                      position: "absolute",
                    }}
                  />
                ) : (
                  <Button
                    onClick={() => setPlaying(v.id)}
                    aria-label={`Play ${v.title}`}
                    sx={{
                      width: "100%",
                      height: "100%",
                      p: 0,
                      position: "absolute",
                    }}
                  >
                    <Box
                      component="img"
                      src={`https://i.ytimg.com/vi/${v.youtube_video_id}/hqdefault.jpg`}
                      alt=""
                      loading="lazy"
                      referrerPolicy="no-referrer"
                      sx={{
                        width: "100%",
                        height: "100%",
                        objectFit: "cover",
                        opacity: 0.65,
                      }}
                    />
                    <Box
                      component="span"
                      sx={{
                        position: "absolute",
                        color: "#fff",
                        bgcolor: "#b81430",
                        px: 2,
                        py: 1,
                        borderRadius: 2,
                      }}
                    >
                      ▶ Play
                    </Box>
                  </Button>
                )}
              </Box>
              <CardContent>
                <Typography fontWeight={800}>{v.title}</Typography>
                {v.category && (
                  <Chip label={v.category} size="small" sx={{ my: 1 }} />
                )}
                {v.event_name && (
                  <Typography variant="body2">{v.event_name}</Typography>
                )}
                {v.fighter_names && (
                  <Typography variant="body2">{v.fighter_names}</Typography>
                )}
                <Button
                  component="a"
                  href={`https://www.youtube.com/watch?v=${v.youtube_video_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  size="small"
                  sx={{ mt: 1 }}
                >
                  Watch on YouTube
                </Button>
              </CardContent>
            </Card>
          ))}
        </Box>
      </CardContent>
    </Card>
  );
}
