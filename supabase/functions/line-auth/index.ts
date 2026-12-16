import { createClient } from "https://esm.sh/@supabase/supabase-js@2.45.0";
import { SignJWT } from "https://deno.land/x/jose@v5.2.4/index.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const { idToken, inviteToken } = await req.json();
    if (!idToken) {
      return new Response(JSON.stringify({ error: "idToken is required" }), {
        status: 400,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const lineChannelId = Deno.env.get("LINE_CHANNEL_ID")!;
    const supabaseUrl = Deno.env.get("SUPABASE_URL")!;
    const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const jwtSecret = Deno.env.get("APP_JWT_SECRET")!;

    const verifyRes = await fetch("https://api.line.me/oauth2/v2.1/verify", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        id_token: idToken,
        client_id: lineChannelId,
      }),
    });

    if (!verifyRes.ok) {
      const errText = await verifyRes.text();
      return new Response(JSON.stringify({ error: "Invalid LINE token", detail: errText }), {
        status: 401,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const lineProfile = await verifyRes.json();
    const lineUserId: string = lineProfile.sub;
    const lineDisplayName: string = lineProfile.name || "LINEユーザー";
    const avatarUrl: string | null = lineProfile.picture || null;

    const supabaseAdmin = createClient(supabaseUrl, serviceRoleKey);

    const { data: existingUser } = await supabaseAdmin
      .from("users")
      .select("*")
      .eq("line_user_id", lineUserId)
      .maybeSingle();

    let appUser = existingUser;
    if (!appUser) {
      const { data: created, error: insertErr } = await supabaseAdmin
        .from("users")
        .insert({
          line_user_id: lineUserId,
          line_display_name: lineDisplayName,
          app_nickname: lineDisplayName,
          avatar_url: avatarUrl,
          status: "active",
        })
        .select()
        .single();
      if (insertErr) throw insertErr;
      appUser = created;
    } else {
      const { data: updated, error: updateErr } = await supabaseAdmin
        .from("users")
        .update({
          line_display_name: lineDisplayName,
          avatar_url: avatarUrl,
          status: "active",
          updated_at: new Date().toISOString(),
        })
        .eq("id", appUser.id)
        .select()
        .single();
      if (updateErr) throw updateErr;
      appUser = updated;
    }

    let joinedGroupId: string | null = null;
    if (inviteToken) {
      const { data: group } = await supabaseAdmin
        .from("groups")
        .select("id")
        .eq("invite_token", inviteToken)
        .maybeSingle();

      if (group) {
        await supabaseAdmin
          .from("group_members")
          .upsert(
            { group_id: group.id, user_id: appUser.id, role: "member" },
            { onConflict: "group_id,user_id" }
          );
        joinedGroupId = group.id;
      }
    }

    const secretKey = new TextEncoder().encode(jwtSecret);
    const accessToken = await new SignJWT({
      sub: appUser.id,
      role: "authenticated",
      aud: "authenticated",
    })
      .setProtectedHeader({ alg: "HS256", typ: "JWT" })
      .setIssuedAt()
      .setExpirationTime("7d")
      .sign(secretKey);

    return new Response(
      JSON.stringify({ accessToken, user: appUser, joinedGroupId }),
      {
        status: 200,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      }
    );
  } catch (err) {
    return new Response(JSON.stringify({ error: String(err) }), {
      status: 500,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
