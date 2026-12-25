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

  let step = "init";
  try {
    step = "parse_body";
    const { idToken, inviteToken } = await req.json();
    if (!idToken) {
      return new Response(JSON.stringify({ error: "idToken is required", step }), {
        status: 400,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    step = "read_env";
    const lineChannelId = Deno.env.get("LINE_CHANNEL_ID");
    const supabaseUrl = Deno.env.get("SUPABASE_URL");
    const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
    const jwtSecret = Deno.env.get("APP_JWT_SECRET");

    if (!lineChannelId || !supabaseUrl || !serviceRoleKey || !jwtSecret) {
      throw new Error(
        `Missing env: ${[
          !lineChannelId && "LINE_CHANNEL_ID",
          !supabaseUrl && "SUPABASE_URL",
          !serviceRoleKey && "SUPABASE_SERVICE_ROLE_KEY",
          !jwtSecret && "APP_JWT_SECRET",
        ]
          .filter(Boolean)
          .join(", ")}`
      );
    }

    step = "verify_line_token";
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
      console.error(`line-auth failed at ${step}:`, errText);
      return new Response(
        JSON.stringify({ error: "Invalid LINE token", step, detail: errText }),
        {
          status: 401,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        }
      );
    }

    const lineProfile = await verifyRes.json();
    const lineUserId: string = lineProfile.sub;
    const lineDisplayName: string = lineProfile.name || "LINEユーザー";
    const avatarUrl: string | null = lineProfile.picture || null;

    step = "init_supabase_admin";
    const supabaseAdmin = createClient(supabaseUrl, serviceRoleKey);

    step = "db_select_user";
    const { data: existingUser, error: selectErr } = await supabaseAdmin
      .from("users")
      .select("*")
      .eq("line_user_id", lineUserId)
      .maybeSingle();
    if (selectErr) throw new Error(`${step}: ${selectErr.message}`);

    let appUser = existingUser;
    if (!appUser) {
      step = "db_insert_user";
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
      if (insertErr) throw new Error(`${step}: ${insertErr.message}`);
      appUser = created;
    } else {
      step = "db_update_user";
      const { data: updated, error: updateErr } = await supabaseAdmin
        .from("users")
        .update({
          line_display_name: lineDisplayName,
          avatar_url: avatarUrl,
          status: "active",
          last_login_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        })
        .eq("id", appUser.id)
        .select()
        .single();
      if (updateErr) throw new Error(`${step}: ${updateErr.message}`);
      appUser = updated;
    }

    let joinedGroupId: string | null = null;
    if (inviteToken) {
      step = "db_select_group";
      const { data: group, error: groupErr } = await supabaseAdmin
        .from("groups")
        .select("id")
        .eq("invite_token", inviteToken)
        .maybeSingle();
      if (groupErr) throw new Error(`${step}: ${groupErr.message}`);

      if (group) {
        step = "db_upsert_group_member";
        const { error: memberErr } = await supabaseAdmin
          .from("group_members")
          .upsert(
            { group_id: group.id, user_id: appUser.id, role: "member" },
            { onConflict: "group_id,user_id" }
          );
        if (memberErr) throw new Error(`${step}: ${memberErr.message}`);
        joinedGroupId = group.id;
      }
    }

    step = "sign_jwt";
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
      JSON.stringify({ accessToken, user: appUser, joinedGroupId, previousLastLoginAt: existingUser?.last_login_at || null }),
      {
        status: 200,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      }
    );
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    console.error(`line-auth error at ${step}`, message);
    return new Response(JSON.stringify({ error: message, step }), {
      status: 500,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
