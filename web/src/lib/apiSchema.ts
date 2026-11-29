/**
 * Generated from web/openapi.json by `npm run types` (web/generateApiSchema.mjs, which runs openapi-typescript).
 * Do not edit by hand: web/src/test/apiSchema.test.ts fails when this file differs from what the command writes.
 */

export interface paths {
    "/api/admin/accounts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Admin Accounts
         * @description Return every account, with whether it is suspended and the reset link it asked for, and the sign-up links.
         */
        get: operations["admin_accounts_api_admin_accounts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/accounts/{person_id}/memberships": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Memberships Of
         * @description Return the projects an account belongs to with its roles in each: names and roles, no content.
         */
        get: operations["memberships_of_api_admin_accounts__person_id__memberships_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/accounts/{person_id}/reactivate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reactivate Account
         * @description Lift an account's suspension. Answer 204.
         */
        post: operations["reactivate_account_api_admin_accounts__person_id__reactivate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/accounts/{person_id}/remove-from-projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Remove From All Projects
         * @description End every membership of an account that is already suspended. Answer 204.
         */
        post: operations["remove_from_all_projects_api_admin_accounts__person_id__remove_from_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/accounts/{person_id}/reset-link": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give Reset Link
         * @description Make a one-time reset link for an account; its token is in this answer alone.
         */
        post: operations["give_reset_link_api_admin_accounts__person_id__reset_link_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/accounts/{person_id}/suspend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Suspend Account
         * @description Suspend an account, alone or with its removal from all projects. Answer 204.
         */
        post: operations["suspend_account_api_admin_accounts__person_id__suspend_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Projects Overview
         * @description Return every project's name, owners, member count and size: no content. For the admin alone.
         */
        get: operations["projects_overview_api_admin_projects_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/projects/{slug}/owner": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Name Owner
         * @description Name an owner for a project with no active owner: a member, or a person from outside by their email.
         */
        post: operations["name_owner_api_admin_projects__slug__owner_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/projects/{slug}/owner-candidates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Owner Candidates
         * @description Return the members the admin may name as the project's owner.
         */
        get: operations["owner_candidates_api_admin_projects__slug__owner_candidates_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/security-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Admin Security Log
         * @description Return the whole security log, newest first, or one project's events. For the admin alone.
         */
        get: operations["admin_security_log_api_admin_security_log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Tool Settings
         * @description Return the tool's own settings. For the admin alone.
         */
        get: operations["tool_settings_api_admin_settings_get"];
        /**
         * Set Tool Settings
         * @description Open or close sign-up. For the admin alone.
         */
        put: operations["set_tool_settings_api_admin_settings_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/settings/email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set Email On
         * @description Turn email on or off. For the admin alone.
         */
        put: operations["set_email_on_api_admin_settings_email_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/settings/mail-server": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Save Mail Server
         * @description Save the mail server and the tool's address. For the admin alone.
         */
        put: operations["save_mail_server_api_admin_settings_mail_server_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/settings/test-message": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send Test Message
         * @description Send a test message to the admin's own address now. For the admin alone.
         */
        post: operations["send_test_message_api_admin_settings_test_message_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/sign-up-links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Sign Up Links
         * @description Return the sign-up links not used and not cancelled, newest first.
         */
        get: operations["sign_up_links_api_admin_sign_up_links_get"];
        put?: never;
        /**
         * Make Sign Up Link
         * @description Make a one-time sign-up link; its token is in this answer alone.
         */
        post: operations["make_sign_up_link_api_admin_sign_up_links_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/sign-up-links/{link_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Sign Up Link
         * @description Cancel a sign-up link before it is used. Answer 204.
         */
        post: operations["cancel_sign_up_link_api_admin_sign_up_links__link_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/email-confirmations/{link}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Confirm Email
         * @description Make a confirmed new email the account's: the link proves the mailbox, so no sign-in is asked.
         */
        post: operations["confirm_email_api_email_confirmations__link__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/email-off/{link}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Turn Notifications Email Off
         * @description Turn off the notifications email of the account the link names: the page's script, or a mail program's click.
         *
         *     A mail program posts `List-Unsubscribe=One-Click` as a form, so the route reads no body.
         */
        post: operations["turn_notifications_email_off_api_email_off__link__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/email-off/{link}/on": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Turn Notifications Email On
         * @description Turn the notifications email of the account the link names back on, every 15 minutes.
         */
        post: operations["turn_notifications_email_on_api_email_off__link__on_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/first-run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get First Run
         * @description Return what the first run asks for.
         */
        get: operations["get_first_run_api_first_run_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/first-run/admin": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Admin
         * @description Create the admin, and sign them in.
         */
        post: operations["create_admin_api_first_run_admin_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/invitations/{link}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Invitation
         * @description Return what an invitation link shows before it is used: the project, the roles and who asks.
         */
        get: operations["read_invitation_api_invitations__link__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/invitations/{link}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Invitation Link
         * @description Join a project with an invitation link, as the person signed in.
         */
        post: operations["accept_invitation_link_api_invitations__link__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/invitations/{link}/account": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Invitation With Account
         * @description Create an account from an invitation link, join its project, and sign the new person in.
         */
        post: operations["accept_invitation_with_account_api_invitations__link__account_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/lookups": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lookups
         * @description Return the names and colours of the catalog's values, which every project shares.
         */
        get: operations["lookups_api_lookups_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Me
         * @description Return the person signed in.
         */
        get: operations["get_me_api_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/agents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Agents
         * @description Return the agents of the person signed in.
         */
        get: operations["my_agents_api_me_agents_get"];
        put?: never;
        /**
         * Create Agent
         * @description Create an agent owned by the person signed in.
         */
        post: operations["create_agent_api_me_agents_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/agents/{agent_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Rename Agent
         * @description Change an agent's name. For its owner.
         */
        patch: operations["rename_agent_api_me_agents__agent_id__patch"];
        trace?: never;
    };
    "/api/me/agents/{agent_id}/drafts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Set Agent Drafts
         * @description Turn the agent's draft setting on or off. For its owner.
         */
        patch: operations["set_agent_drafts_api_me_agents__agent_id__drafts_patch"];
        trace?: never;
    };
    "/api/me/agents/{agent_id}/retire": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Retire Agent
         * @description Retire an agent for good: its token revoked, its memberships ended. For its owner. Answer 204.
         */
        post: operations["retire_agent_api_me_agents__agent_id__retire_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/agents/{agent_id}/token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Agent Token
         * @description Issue an agent a new agent token, shown in this answer alone. For its owner.
         */
        post: operations["create_agent_token_api_me_agents__agent_id__token_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/agents/{agent_id}/token/revoke": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revoke Agent Token
         * @description Revoke an agent's agent token, at once. For its owner.
         */
        post: operations["revoke_agent_token_api_me_agents__agent_id__token_revoke_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/browser-zone": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set Browser Zone
         * @description Follow the browser's zone while the person picked none.
         */
        put: operations["set_browser_zone_api_me_browser_zone_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Change Email
         * @description Change the person's own email.
         */
        put: operations["change_email_api_me_email_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/email-confirmation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Cancel Email Change
         * @description Cancel the person's new email that waits for its link.
         */
        delete: operations["cancel_email_change_api_me_email_confirmation_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/home": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Home
         * @description Return the person's projects with their pulse, and their tasks: what the page "Home" shows.
         */
        get: operations["home_api_me_home_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/invitations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Invitations
         * @description Return the invitations into the account of the person signed in that wait for their answer.
         */
        get: operations["my_invitations_api_me_invitations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/invitations/{invitation_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Invitation
         * @description Accept an invitation into the person's account: they join its project with its roles.
         */
        post: operations["accept_invitation_api_me_invitations__invitation_id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/invitations/{invitation_id}/decline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Decline Invitation
         * @description Decline an invitation into the person's account. Answer 204.
         */
        post: operations["decline_invitation_api_me_invitations__invitation_id__decline_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/last-project": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Remember Last Project
         * @description Keep the project the person opened as the one their next sign-in lands on. Answer 204, kept or not.
         */
        put: operations["remember_last_project_api_me_last_project_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Notifications
         * @description Return the person's newest notifications across their projects; this request never renews their session.
         */
        get: operations["my_notifications_api_me_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/notifications/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Read Notifications
         * @description Mark notifications read: the ones named, or every unread one.
         */
        post: operations["read_notifications_api_me_notifications_read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/notify-every": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set Notify Every
         * @description Set how often the person's notifications are emailed.
         */
        put: operations["set_notify_every_api_me_notify_every_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/owner-grants/{grant_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Owner Grant
         * @description Accept an owner grant: the person becomes an owner of its project.
         */
        post: operations["accept_owner_grant_api_me_owner_grants__grant_id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/owner-grants/{grant_id}/decline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Decline Owner Grant
         * @description Decline an owner grant. Answer 204.
         */
        post: operations["decline_owner_grant_api_me_owner_grants__grant_id__decline_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Change Password
         * @description Change the person's own password, and end their other sessions. Answer 204.
         */
        put: operations["change_password_api_me_password_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Update Profile
         * @description Change the person's own name, UI language, stall days and time zone.
         */
        put: operations["update_profile_api_me_profile_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Projects
         * @description Return the person's projects, with their roles and what waits in each, and the project they opened last.
         */
        get: operations["my_projects_api_me_projects_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/security-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Sign Ins
         * @description Return the person's own sign-in attempts, newest first.
         */
        get: operations["my_sign_ins_api_me_security_log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me/tasks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Tasks
         * @description Return everything whose ball is the person's, across their projects.
         */
        get: operations["my_tasks_api_me_tasks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Project
         * @description Set the link of the project's code repo. For its owners. Answer 204.
         */
        patch: operations["update_project_api_p__slug__patch"];
        trace?: never;
    };
    "/api/p/{slug}/agents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add My Agent
         * @description Add one of the person's own agents to the project, with roles they hold. Answer 204.
         */
        post: operations["add_my_agent_api_p__slug__agents_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/agents/{agent_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Remove My Agent
         * @description Remove an agent from the project: its owner's call, or any owner's. Answer 204.
         */
        delete: operations["remove_my_agent_api_p__slug__agents__agent_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/attachments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Upload Attachment
         * @description Upload a pasted image as an attachment.
         */
        post: operations["upload_attachment_api_p__slug__attachments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/attachments/{attachment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Attachment File
         * @description Return the attachment's file itself.
         */
        get: operations["get_attachment_file_api_p__slug__attachments__attachment_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/board": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Board
         * @description Return the tickets' board: the open tickets, the closed of 30 days and the deferred, with the monitor.
         */
        get: operations["get_board_api_p__slug__board_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/bootstrap": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Bootstrap
         * @description Return the frame's shell: the project, the roles, the people and the lookup tables.
         */
        get: operations["get_bootstrap_api_p__slug__bootstrap_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/checks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Check
         * @description Create a check with an automatic code. A repeat key sent again gets the first answer.
         */
        post: operations["create_check_api_p__slug__checks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/checks/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Check
         * @description Return the check page, its strip's line in the scope.
         */
        get: operations["get_check_api_p__slug__checks__code__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Check
         * @description Edit a check; a changed text becomes a new version.
         */
        patch: operations["update_check_api_p__slug__checks__code__patch"];
        trace?: never;
    };
    "/api/p/{slug}/checks/{code}/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Check History
         * @description Return the next rounds of the check's history from `offset`: the check page's "Show more".
         */
        get: operations["get_check_history_api_p__slug__checks__code__history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/checks/{code}/{state}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Check Active
         * @description Deactivate or activate a check.
         */
        post: operations["set_check_active_api_p__slug__checks__code___state__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/counts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Counts
         * @description Return what the frame shows that a save changes: what waits, the round in view, the menu, the tree.
         */
        get: operations["get_counts_api_p__slug__counts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/drafts/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Drafts
         * @description Accept waiting drafts, once for its repeat key.
         */
        post: operations["accept_drafts_api_p__slug__drafts_accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/drafts/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject Drafts
         * @description Reject waiting drafts, once for its repeat key.
         */
        post: operations["reject_drafts_api_p__slug__drafts_reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/drafts/{batch_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Draft Review
         * @description Read a waiting batch whole for its review page.
         */
        get: operations["draft_review_api_p__slug__drafts__batch_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/drafts/{draft_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Edit And Accept Draft
         * @description Accept one waiting draft with an edited text and place, once for its repeat key.
         */
        post: operations["edit_and_accept_draft_api_p__slug__drafts__draft_id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/environments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Environment
         * @description Add an environment at the end of the list. For the owners.
         */
        post: operations["add_environment_api_p__slug__environments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/environments/{environment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Environment
         * @description Delete an environment. For the owners. Answer 204.
         */
        delete: operations["delete_environment_api_p__slug__environments__environment_id__delete"];
        options?: never;
        head?: never;
        /**
         * Rename Environment
         * @description Rename an environment. For the owners.
         */
        patch: operations["rename_environment_api_p__slug__environments__environment_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/environments/{environment_id}/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Move Environment
         * @description Put an environment before another, or at the end, and answer the list. For the owners.
         */
        post: operations["move_environment_api_p__slug__environments__environment_id__move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/environments/{environment_id}/{state}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Environment Active
         * @description Disable or enable an environment. For the owners.
         */
        post: operations["set_environment_active_api_p__slug__environments__environment_id___state__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/fixer-does-not-judge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Set Fixer Does Not Judge
         * @description Turn the fixer-does-not-judge setting on or off. For the project's owners.
         */
        patch: operations["set_fixer_does_not_judge_api_p__slug__fixer_does_not_judge_patch"];
        trace?: never;
    };
    "/api/p/{slug}/invitations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Pending Invitations
         * @description Return the invitations that wait for an answer. For the owners.
         */
        get: operations["pending_invitations_api_p__slug__invitations_get"];
        put?: never;
        /**
         * Invite
         * @description Invite the person whose account has this email, with these roles. For the owners.
         */
        post: operations["invite_api_p__slug__invitations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/invitations/link": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Invite By Link
         * @description Make an invitation link for a person with no account; its token is in this answer alone. For the owners.
         */
        post: operations["invite_by_link_api_p__slug__invitations_link_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/invitations/{invitation_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Invitation
         * @description Cancel an invitation before it is used. For the owners. Answer 204.
         */
        post: operations["cancel_invitation_api_p__slug__invitations__invitation_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/leave": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Leave Project
         * @description Leave the project by oneself. The last owner cannot. Answer 204.
         */
        post: operations["leave_project_api_p__slug__leave_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/library": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Library
         * @description Return the library: the tree, the checks of the place chosen, the coverage and the check chosen.
         *
         *     With `pre` it also returns the place's prerequisites panel.
         */
        get: operations["get_library_api_p__slug__library_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Members
         * @description Return the project's members with their roles, and the owner grants that wait for an answer.
         */
        get: operations["list_members_api_p__slug__members_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/members/{person_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Remove Member
         * @description End a member's access at once. For the owners, another owner excepted. Answer 204.
         */
        delete: operations["remove_member_api_p__slug__members__person_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/members/{person_id}/away": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Member Away
         * @description Set away a member who left with no warning. For the owners. Answer 204.
         */
        post: operations["set_member_away_api_p__slug__members__person_id__away_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/members/{person_id}/owner-grants": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Grant Owner
         * @description Offer a member the owner role, as a transfer when `drop_mine` is true.
         */
        post: operations["grant_owner_api_p__slug__members__person_id__owner_grants_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/members/{person_id}/roles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Change Roles
         * @description Set the roles a member holds. For the owners, an owner's own roles excepted. Answer 204.
         */
        put: operations["change_roles_api_p__slug__members__person_id__roles_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Node
         * @description Create a top section or a branch.
         */
        post: operations["create_node_api_p__slug__nodes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Node
         * @description Return a section or branch page; `at`, the check the person came back from, opens its place on it, in `scope`.
         */
        get: operations["get_node_api_p__slug__nodes__node_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Node
         * @description Edit a node.
         */
        patch: operations["update_node_api_p__slug__nodes__node_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}/checks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Place Checks
         * @description Return a window of one place's checks on a section's or branch's page: sent by the act.
         */
        get: operations["get_place_checks_api_p__slug__nodes__node_id__checks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}/prerequisites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Prerequisite
         * @description Add a prerequisite to a node. A repeat key sent again gets the first answer.
         */
        post: operations["add_prerequisite_api_p__slug__nodes__node_id__prerequisites_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}/tickets/closed": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Place Closed Tickets
         * @description Return a page of a section's or branch's closed tickets of one kind, newest closed first.
         */
        get: operations["get_place_closed_tickets_api_p__slug__nodes__node_id__tickets_closed_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}/tiles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Tile Page
         * @description Return a window of a place's tiles in the person's round in view: sent by the act that shows them.
         */
        get: operations["get_tile_page_api_p__slug__nodes__node_id__tiles_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/nodes/{node_id}/{state}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Node Active
         * @description Deactivate or activate a node.
         */
        post: operations["set_node_active_api_p__slug__nodes__node_id___state__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/owner-grants/{grant_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Owner Grant
         * @description Cancel an owner grant before it is answered. For its granter. Answer 204.
         */
        post: operations["cancel_owner_grant_api_p__slug__owner_grants__grant_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/prerequisites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Root Prerequisite
         * @description Add a prerequisite of the project's own, which reaches every section. A repeat key sent again gets the first answer.
         */
        post: operations["add_root_prerequisite_api_p__slug__prerequisites_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/prerequisites/{prerequisite_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Prerequisite
         * @description Edit a prerequisite.
         */
        patch: operations["update_prerequisite_api_p__slug__prerequisites__prerequisite_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/prerequisites/{prerequisite_id}/{state}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Prerequisite Active
         * @description Deactivate or activate a prerequisite. Answer 204.
         */
        post: operations["set_prerequisite_active_api_p__slug__prerequisites__prerequisite_id___state__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/product-languages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Product Language
         * @description Add a product language at the end of the list. For the owners.
         */
        post: operations["add_product_language_api_p__slug__product_languages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/product-languages/{product_language_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Product Language
         * @description Delete a product language. For the owners. Answer 204.
         */
        delete: operations["delete_product_language_api_p__slug__product_languages__product_language_id__delete"];
        options?: never;
        head?: never;
        /**
         * Rename Product Language
         * @description Rename a product language. For the owners.
         */
        patch: operations["rename_product_language_api_p__slug__product_languages__product_language_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/product-languages/{product_language_id}/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Move Product Language
         * @description Put a product language before another, or at the end, and answer the list. For the owners.
         */
        post: operations["move_product_language_api_p__slug__product_languages__product_language_id__move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/product-languages/{product_language_id}/{state}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Product Language Active
         * @description Disable or enable a product language. For the owners.
         */
        post: operations["set_product_language_active_api_p__slug__product_languages__product_language_id___state__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/releases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Releases
         * @description Return the project's releases and rounds, and the page of the release chosen (`card=rel:1`; `rnd:2` for a round).
         */
        get: operations["list_releases_api_p__slug__releases_get"];
        put?: never;
        /**
         * Create Release
         * @description Create a release. For the owners.
         */
        post: operations["create_release_api_p__slug__releases_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/releases/names": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Release Names
         * @description List the project's releases by name, for a form's menu.
         */
        get: operations["release_names_api_p__slug__releases_names_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/releases/rounds": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Release Rounds
         * @description Return a page of a release's rounds, or of "No release" with no release named: the list's "Show more".
         */
        get: operations["list_release_rounds_api_p__slug__releases_rounds_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/releases/{release_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Release Page
         * @description Read a release's page: each environment's latest round in it, and the open tickets found in it.
         */
        get: operations["release_page_api_p__slug__releases__release_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Release
         * @description Correct an open release's name and target date. For the owners.
         */
        patch: operations["update_release_api_p__slug__releases__release_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/releases/{release_id}/release": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Mark Released
         * @description Mark a release released, once its rounds are closed and its verdict is "ready". For the owners.
         */
        post: operations["mark_released_api_p__slug__releases__release_id__release_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/releases/{release_id}/verdict": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give Verdict
         * @description Give an open release its readiness verdict: ready, or not ready with the reason. For the owners.
         */
        post: operations["give_verdict_api_p__slug__releases__release_id__verdict_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/flow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report Flow
         * @description Read the tickets' flow.
         */
        get: operations["report_flow_api_p__slug__reports_flow_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/hot-spots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report Hot Spots
         * @description Read hot spots.
         */
        get: operations["report_hot_spots_api_p__slug__reports_hot_spots_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/my-performance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report My Performance
         * @description Read my numbers and my agents'.
         */
        get: operations["report_my_performance_api_p__slug__reports_my_performance_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/quality": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report Quality
         * @description Read the project and its quality.
         */
        get: operations["report_quality_api_p__slug__reports_quality_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/stability": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report Stability
         * @description Read the checks' stability, with a page of the checks under the pattern.
         */
        get: operations["report_stability_api_p__slug__reports_stability_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/team": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report Team
         * @description Read the team's numbers.
         */
        get: operations["report_team_api_p__slug__reports_team_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/reports/{report}/file": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Report File
         * @description Download one report as an Excel file, with the filters picked.
         */
        get: operations["report_file_api_p__slug__reports__report__file_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/round": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Round Page
         * @description Return the round's page: the round in view as a map, the card `open_node` open at `at` in the scope.
         *
         *     `with_window` false leaves out the open card's tiles: a reload after a write, whose pane reads its own page.
         */
        get: operations["get_round_page_api_p__slug__round_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Rounds
         * @description List the running rounds and the newest closed ones from `offset`.
         */
        get: operations["list_rounds_api_p__slug__rounds_get"];
        put?: never;
        /**
         * Start Rounds
         * @description Start one round per environment given, all or none. A repeat key sent again gets the first answer.
         */
        post: operations["start_rounds_api_p__slug__rounds_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/compare": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Compare Rounds
         * @description Compare two rounds; with none given, the round in view against the one before it. `all` adds the unchanged checks.
         */
        get: operations["compare_rounds_api_p__slug__rounds_compare_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/leave": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Leave Round
         * @description Take the caller's round out of view.
         */
        post: operations["leave_round_api_p__slug__rounds_leave_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Round
         * @description Correct a running round's release, name and build.
         */
        patch: operations["update_round_api_p__slug__rounds__round_id__patch"];
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Close Round
         * @description Close a round.
         */
        post: operations["close_round_api_p__slug__rounds__round_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/enter": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Enter Round
         * @description Put a round in the caller's view.
         */
        post: operations["enter_round_api_p__slug__rounds__round_id__enter_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/parts/assign": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Assign Part
         * @description Assign a section, a branch, a check or the whole of a running round to a tester. For an owner or its starter.
         */
        post: operations["assign_part_api_p__slug__rounds__round_id__parts_assign_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/parts/give-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give Back Part
         * @description Give back a place of one's queue to the round's pool, with a written reason. For its holder.
         */
        post: operations["give_back_part_api_p__slug__rounds__round_id__parts_give_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/parts/take": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Take Part
         * @description Take a place of a running round from its pool, or from an away person. For a tester.
         */
        post: operations["take_part_api_p__slug__rounds__round_id__parts_take_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Tick Prerequisite
         * @description Tick or untick a prerequisite in a round. Answer 204.
         */
        put: operations["tick_prerequisite_api_p__slug__rounds__round_id__prerequisites__prerequisite_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/product-languages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Round Language
         * @description Add a product language to a running round.
         */
        post: operations["add_round_language_api_p__slug__rounds__round_id__product_languages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/product-languages/{product_language_id}/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Preview Round Language
         * @description Read a running round's counts with a product language added, without adding it.
         */
        get: operations["preview_round_language_api_p__slug__rounds__round_id__product_languages__product_language_id__preview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/release": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Set Round Release
         * @description Put a running round in another release, or in none.
         */
        patch: operations["set_round_release_api_p__slug__rounds__round_id__release_patch"];
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Round Report
         * @description Read what a round found.
         */
        get: operations["round_report_api_p__slug__rounds__round_id__report_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/results/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Record Result
         * @description Save a check's result in a round. A repeat key sent again gets the first answer.
         */
        put: operations["record_result_api_p__slug__rounds__round_id__results__code__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/sections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Round Sections
         * @description Who holds which section and branch of a running round.
         */
        get: operations["round_sections_api_p__slug__rounds__round_id__sections_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Section Checks
         * @description Return the checks a section's or branch's take or give back form lists: sent by the act.
         */
        get: operations["section_checks_api_p__slug__rounds__round_id__sections__node_id__checks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Search
         * @description Search the checks and the tickets.
         */
        get: operations["search_api_p__slug__search_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/security-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Security Log
         * @description Return the events that concern the project, newest first. For its owners.
         */
        get: operations["get_security_log_api_p__slug__security_log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Settings
         * @description Return the project's environments, and whether the person who asks may change them.
         */
        get: operations["get_settings_api_p__slug__settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/state": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set My State
         * @description Set oneself Available or Away in the project. Answer 204.
         */
        put: operations["set_my_state_api_p__slug__state_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Tickets
         * @description Return one kind's tab in the tickets table, with its filters, its scope and its counters; `all` keeps every kind.
         */
        get: operations["list_tickets_api_p__slug__tickets_get"];
        put?: never;
        /**
         * Create Ticket
         * @description Open a ticket by hand. A repeat key sent again gets the first answer.
         */
        post: operations["create_ticket_api_p__slug__tickets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets/closed": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Closed Tickets
         * @description Return a page of the closed tickets, newest first; `before_id` asks for the page after the one given.
         */
        get: operations["list_closed_tickets_api_p__slug__tickets_closed_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Ticket
         * @description Return the ticket page.
         */
        get: operations["get_ticket_api_p__slug__tickets__code__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets/{code}/actions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Act On Ticket
         * @description Apply an action to a ticket: comment, request info, start fix, close and the rest. A repeat key sent again gets the first answer.
         */
        post: operations["act_on_ticket_api_p__slug__tickets__code__actions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets/{code}/follow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Follow Ticket
         * @description Follow a ticket with no comment.
         */
        post: operations["follow_ticket_api_p__slug__tickets__code__follow_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tickets/{code}/unfollow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Unfollow Ticket
         * @description Stop following a ticket.
         */
        post: operations["unfollow_ticket_api_p__slug__tickets__code__unfollow_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/tiles/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Tile Card
         * @description Return what a tile's hover card shows, in the person's round in view: sent when the card opens.
         */
        get: operations["get_tile_card_api_p__slug__tiles__code__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/p/{slug}/unclear": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Unclear Queue
         * @description Return the "unclear" checks on their current text in every running round: the /qa-triage queue.
         */
        get: operations["unclear_queue_api_p__slug__unclear_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Projects
         * @description List the active projects the person is a member of.
         */
        get: operations["list_projects_api_projects_get"];
        put?: never;
        /**
         * Create Project
         * @description Create a project, owned by the person who asks.
         */
        post: operations["create_project_api_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reset-links/{link}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Reset Link
         * @description Return what a reset link shows before it is used: the email of its account.
         */
        get: operations["read_reset_link_api_reset_links__link__get"];
        put?: never;
        /**
         * Use Reset Link
         * @description Set a new password from a reset link, and sign the person in: the answer carries the session's cookie.
         */
        post: operations["use_reset_link_api_reset_links__link__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reset-requests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ask Reset Link
         * @description Ask for a reset link for the account of an email. Answer 204 for every email.
         */
        post: operations["ask_reset_link_api_reset_requests_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sign In
         * @description Sign a person in: the answer carries the session's cookie. Four passwords are checked at once.
         */
        post: operations["sign_in_api_sign_in_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sign Out
         * @description End the session and clear its cookie. Answer 204.
         */
        post: operations["sign_out_api_sign_out_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/sign-up": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sign Up
         * @description Create an account while sign-up is open, and sign the new person in.
         */
        post: operations["sign_up_api_sign_up_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/sign-up-links/{link}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Sign Up Link
         * @description Return what a sign-up link shows before it is used: who made it, and when it stops working.
         */
        get: operations["read_sign_up_link_api_sign_up_links__link__get"];
        put?: never;
        /**
         * Sign Up By Link
         * @description Create an account with no project from a sign-up link, and sign the new person in.
         */
        post: operations["sign_up_by_link_api_sign_up_links__link__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /**
         * AccountMembership
         * @description One project an account belongs to, as the suspension dialogs show it: names and roles, no content.
         */
        AccountMembership: {
            /** Other Owners */
            other_owners: string[];
            /** Project Name */
            project_name: string;
            /** Project Slug */
            project_slug: string;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
        };
        /**
         * AccountMemberships
         * @description The projects an account belongs to with its roles in each, and the agents that stop with it.
         */
        AccountMemberships: {
            /** Agents */
            agents: string[];
            /** Memberships */
            memberships: components["schemas"]["AccountMembership"][];
        };
        /**
         * ActivityRow
         * @description A row in "latest activity".
         */
        ActivityRow: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Body */
            body: string | null;
            /** Check Code */
            check_code: string | null;
            /** Done By Key */
            done_by_key: string;
            /**
             * Done By Kind
             * @enum {string}
             */
            done_by_kind: "human" | "agent";
            /** Done By Name */
            done_by_name: string;
            /** Event Type */
            event_type: ("opened" | "comment" | "reply" | "request_info" | "assigned" | "taken" | "start_fix" | "ready_for_retest" | "paused" | "resumed" | "given_back" | "close" | "reopen" | "defer" | "severity_changed" | "priority_changed" | "fixed" | "not_fixed" | "done" | "not_done" | "child_opened") | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "result" | "event";
            /** Result */
            result: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            /** Ticket Code */
            ticket_code: string | null;
        };
        /**
         * AddAgentIn
         * @description A request to add one of the human's own agents to the project, with these roles.
         */
        AddAgentIn: {
            /** Agent Id */
            agent_id: number;
            /** Roles */
            roles: string[];
        };
        /**
         * AdminAccountOut
         * @description An account as the admin's accounts page lists it. It carries nothing of any project but a count.
         *
         *     `reset_asked_at` is when the person asked for a reset link that still waits. `membership_count` says whether a
         *     suspended account still has memberships to remove.
         */
        AdminAccountOut: {
            /** Agent Count */
            agent_count: number;
            /** Email */
            email: string;
            /** Is Admin */
            is_admin: boolean;
            /** Last Sign In At */
            last_sign_in_at: string | null;
            /** Membership Count */
            membership_count: number;
            /** Name */
            name: string;
            /** Person Id */
            person_id: number;
            /** Reset Asked At */
            reset_asked_at: string | null;
            /** Suspended At */
            suspended_at: string | null;
        };
        /**
         * AdminAccounts
         * @description The admin's accounts page in one read: every account, and the sign-up links not used.
         */
        AdminAccounts: {
            /** Accounts */
            accounts: components["schemas"]["AdminAccountOut"][];
            /** Sign Up Links */
            sign_up_links: components["schemas"]["SignUpLinkOut"][];
        };
        /**
         * AgentDrafts
         * @description The agent's draft setting as its owner turns it.
         */
        AgentDrafts: {
            /** On */
            on: boolean;
        };
        /**
         * AgentName
         * @description The one thing a human says about their agent: its name, when they create it and when they rename it.
         */
        AgentName: {
            /** Name */
            name: string;
        };
        /**
         * AgentOut
         * @description An agent as its owner sees it: its name, the state of its agent token, and the projects it is a member of.
         *
         *     `display_name` is the name every timeline shows it by, with its owner's. `token_issued_at` is when the active token
         *     was issued, null when the agent holds none; `token_revoked_at` is the last revocation, and `last_used_at` the last
         *     use of any of its tokens, written at most once a minute. `token_ending` is the active token's last 4 characters,
         *     null with none or for a token issued before its ending was kept.
         */
        AgentOut: {
            /** Display Name */
            display_name: string;
            /** Drafts On */
            drafts_on: boolean;
            /** Id */
            id: number;
            /** Last Used At */
            last_used_at: string | null;
            /** Name */
            name: string;
            /** Projects */
            projects: string[];
            /** Token Ending */
            token_ending: string | null;
            /** Token Issued At */
            token_issued_at: string | null;
            /** Token Revoked At */
            token_revoked_at: string | null;
        };
        /**
         * AgentTokenIssued
         * @description An agent token just issued: the one answer that carries the token itself, which is stored hashed.
         */
        AgentTokenIssued: {
            agent: components["schemas"]["AgentOut"];
            /** Token */
            token: string;
        };
        /**
         * AttachmentOut
         * @description A pasted attachment.
         */
        AttachmentOut: {
            /** Id */
            id: number;
            /** Mime Type */
            mime_type: string;
            /** Original Name */
            original_name: string | null;
            /** Size Bytes */
            size_bytes: number;
            /** Url */
            url: string;
        };
        /**
         * AttentionRow
         * @description A line of "Needs attention": a check blocked or unclear, or an urgent bug, with why.
         */
        AttentionRow: {
            /** Code */
            code: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "blocked" | "unclear" | "urgent";
            /**
             * Pooled
             * @default false
             */
            pooled: boolean;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Reason */
            reason: string;
            /** Result */
            result: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Title */
            title: string;
        };
        /**
         * BallOut
         * @description Whose turn it is: these people, and the project's owners when `owners` is true, the first of whom acts.
         *
         *     Both empty for a ticket no one works on (closed, deferred).
         */
        BallOut: {
            /** Owners */
            owners: boolean;
            /** People */
            people: number[];
        };
        /**
         * BlockLifted
         * @description When a block lifted, and the code of the ticket whose closing lifted it.
         */
        BlockLifted: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Ticket */
            ticket: string;
        };
        /**
         * Board
         * @description The tickets' board in one read.
         *
         *     The open tickets, the closed of the last 30 days and the deferred, each kind's open and urgent counts, the scopes'
         *     counts, and the monitor.
         */
        Board: {
            /** Cards */
            cards: components["schemas"]["BoardCard"][];
            /** Kind Counts */
            kind_counts: {
                [key: string]: components["schemas"]["KindCount"];
            };
            /** Monitor */
            monitor: {
                [key: string]: components["schemas"]["KindMonitor"];
            };
            scope_counts: components["schemas"]["ScopeCounts"];
        };
        /**
         * BoardCard
         * @description A ticket as a card of the board: what the card shows, and the scope it falls in.
         */
        BoardCard: {
            /** Check Code */
            check_code: string | null;
            /** Close Reason */
            close_reason: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind") | null;
            /** Closed At */
            closed_at: string | null;
            /** Code */
            code: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Created By */
            created_by: string;
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            held_by: components["schemas"]["HeldBy"] | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Mine */
            mine: boolean;
            /** Parent Code */
            parent_code: string | null;
            /** Paused At */
            paused_at: string | null;
            /** Pool */
            pool: boolean;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Reopen Count */
            reopen_count: number;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Title */
            title: string;
        };
        /** Body_upload_attachment_api_p__slug__attachments_post */
        Body_upload_attachment_api_p__slug__attachments_post: {
            /** File */
            file: string;
        };
        /**
         * Bootstrap
         * @description The page frame's shell: what stays while the person works in the project.
         *
         *     The project, their roles and permissions, the people, the lookups, the environments and languages, requested when
         *     the project opens and again only by the writes that change it.
         *
         *     `away` is the person's own state in this project; `away_since` is when the person went away here, for the
         *     side panel's line.
         */
        Bootstrap: {
            /** Allowed Commands */
            allowed_commands: ("accept_drafts" | "act_on_ticket" | "add_environment" | "add_my_agent" | "add_prerequisite" | "add_product_language" | "add_root_prerequisite" | "add_round_language" | "assign" | "assign_part" | "attachment_file" | "board" | "bootstrap" | "cancel_invitation" | "cancel_owner_grant" | "change_roles" | "check_history" | "check_page" | "check_read" | "close" | "close_round" | "closed_tickets" | "comment" | "compare" | "counts" | "create_check" | "create_checks" | "create_node" | "create_release" | "create_ticket" | "defer" | "delete_environment" | "delete_product_language" | "draft_review" | "edit_and_accept_draft" | "enter_round" | "follow_ticket" | "give_back" | "give_back_on_leaving" | "give_back_part" | "give_verdict" | "grant_owner" | "invite" | "invite_by_link" | "leave_project" | "leave_round" | "library" | "mark_released" | "member_list" | "move_environment" | "move_product_language" | "next_check" | "node_page" | "pause" | "pending_invitations" | "place_checks" | "place_closed_tickets" | "preview_round_language" | "project_security_log" | "project_settings" | "ready_for_retest" | "record_result" | "reject_drafts" | "release_list" | "release_names" | "release_page" | "release_rounds" | "remove_member" | "remove_my_agent" | "rename_environment" | "rename_product_language" | "reopen" | "report_file" | "report_flow" | "report_hot_spots" | "report_my_performance" | "report_quality" | "report_stability" | "report_team" | "request_info" | "resume" | "retest_verdict" | "rewrite_unclear_check" | "round_list" | "round_page" | "round_report" | "round_sections" | "search" | "section_checks" | "set_check_active" | "set_environment_active" | "set_fixer_does_not_judge" | "set_member_away" | "set_my_state" | "set_node_active" | "set_prerequisite_active" | "set_priority" | "set_product_language_active" | "set_round_release" | "set_severity" | "start_fix" | "start_rounds" | "take" | "take_part" | "tick_prerequisite" | "ticket_list" | "ticket_page" | "ticket_read" | "tile_card" | "tile_page" | "unclear_queue" | "unfollow_ticket" | "update_check" | "update_node" | "update_prerequisite" | "update_project" | "update_release" | "update_round" | "upload")[];
            /**
             * Away
             * @default false
             */
            away: boolean;
            /** Away Since */
            away_since: string | null;
            /** Environments */
            environments: components["schemas"]["Ref"][];
            lookups: components["schemas"]["Lookups"];
            /** My Roles */
            my_roles: ("owner" | "tester" | "developer")[];
            /** People */
            people: components["schemas"]["PersonOut"][];
            /** Product Languages */
            product_languages: components["schemas"]["Ref"][];
            project: components["schemas"]["ProjectOut"];
            /** Two People */
            two_people: boolean;
        };
        /**
         * BrowserZoneIn
         * @description The zone the person's browser is in, which an automatic zone follows.
         */
        BrowserZoneIn: {
            /** Time Zone */
            time_zone: string;
        };
        /**
         * CarriedTicket
         * @description An open ticket found in a released release's round, as an open release's page shows it.
         */
        CarriedTicket: {
            /** Release */
            release: string;
            ticket: components["schemas"]["TicketBrief"];
        };
        /**
         * CheckAt
         * @description A check a dialog lists: its code, and the branch it sits in (its section's title for a check on the section).
         */
        CheckAt: {
            /** Branch */
            branch: string;
            /** Code */
            code: string;
        };
        /**
         * CheckCreate
         * @description A request to create a check. Its code is assigned automatically from the section's prefix.
         */
        CheckCreate: {
            /**
             * Check Kind
             * @default field
             * @enum {string}
             */
            check_kind?: "field" | "scenario";
            /** Check Type */
            check_type: string;
            /** Element */
            element: string;
            /**
             * Languages
             * @default none
             * @enum {string}
             */
            languages?: "none" | "all" | "some";
            /** Node Id */
            node_id: number;
            /** Product Language Ids */
            product_language_ids?: number[];
            /** Related Ticket Code */
            related_ticket_code?: string | null;
            /** Steps */
            steps: components["schemas"]["StepIn"][];
        };
        /**
         * CheckDetail
         * @description The full check page.
         *
         *     `earlier_results` are the saves of the round in view before the latest, newest first; empty with no round in
         *     view. `block_lifted` says when the check's block lifted and which ticket's closing lifted it; None unless the latest save in that round is a lifted block.
         *     `not_in_round_languages` says the round in view runs and the check takes none of its languages: it takes no result
         *     there. `place_is_live` says the check's section and every branch above it are active: under a disabled one it takes
         *     no result (08d). `product_languages` are the languages the check takes in the round in view (with none, in a round
         *     started now), each with its latest result there; empty for a check with one result and no language.
         *     `new_ticket_at` says, for each language the check takes in the round in view (one row with no language when it takes
         *     none), where a "note" opens a new ticket.
         *     `holder_id` is who holds the check in the round in view (none: its pool); `allowed_actions` are what the person may
         *     do to it there (`pools.check_actions`). `held_elsewhere` are the checks of its branch that wait for a result in an
         *     available colleague's queue, by holder.
         */
        CheckDetail: {
            /**
             * Allowed Actions
             * @default []
             */
            allowed_actions: ("record_result" | "assign_part" | "take_part" | "give_back_part")[];
            block_lifted: components["schemas"]["BlockLifted"] | null;
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /** Code */
            code: string;
            created: components["schemas"]["Stamp"];
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            current: components["schemas"]["CheckVersionOut"];
            current_result: components["schemas"]["ResultOut"] | null;
            /** Earlier Results */
            earlier_results: components["schemas"]["ResultOut"][];
            /**
             * Held Elsewhere
             * @default []
             */
            held_elsewhere: components["schemas"]["HeldElsewhere"][];
            /** History */
            history: components["schemas"]["RoundHistoryRow"][];
            /** History Total */
            history_total: number;
            /** Holder Id */
            holder_id: number | null;
            /** Id */
            id: number;
            /** In Scope */
            in_scope: boolean | null;
            /** Is Active */
            is_active: boolean;
            /**
             * Joined
             * @default []
             */
            joined: components["schemas"]["JoinedRound"][];
            /**
             * Languages
             * @enum {string}
             */
            languages: "none" | "all" | "some";
            /** New Ticket At */
            new_ticket_at: components["schemas"]["NewTicketAt"][];
            /** Next Code */
            next_code: string | null;
            next_target: components["schemas"]["NextTarget"] | null;
            /** Node Id */
            node_id: number;
            /** Not In Round Languages */
            not_in_round_languages: boolean;
            /** Place Is Live */
            place_is_live: boolean;
            /** Position */
            position: number;
            /**
             * Prerequisites
             * @default []
             */
            prerequisites: components["schemas"]["PrerequisiteGroup"][];
            /** Prev Code */
            prev_code: string | null;
            /** Product Language Ids */
            product_language_ids: number[];
            /** Product Languages */
            product_languages: components["schemas"]["CheckLanguageResult"][];
            related_ticket: components["schemas"]["TicketBrief"] | null;
            round_counts: components["schemas"]["Counts"] | null;
            /** Siblings Total */
            siblings_total: number;
            /**
             * Strip
             * @default []
             */
            strip: components["schemas"]["MapSection"][];
            strip_line: components["schemas"]["TilePage"] | null;
            /** Tickets */
            tickets: components["schemas"]["TicketBrief"][];
            /** Versions */
            versions: components["schemas"]["CheckVersionOut"][];
        };
        /**
         * CheckHistory
         * @description A page of a check's history across rounds, newest first: its rows, how many rounds in all, where it began.
         */
        CheckHistory: {
            /** Offset */
            offset: number;
            /** Rows */
            rows: components["schemas"]["RoundHistoryRow"][];
            /** Total */
            total: number;
        };
        /**
         * CheckLanguageResult
         * @description One product language of a check, with its latest result in the round in view, counted or not.
         */
        CheckLanguageResult: {
            product_language: components["schemas"]["Ref"];
            result: components["schemas"]["ResultOut"] | null;
        };
        /**
         * CheckOut
         * @description A changed check, or a waiting draft with no code, version 0 and `draft_id`.
         */
        CheckOut: {
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /** Code */
            code: string | null;
            /** Current Version */
            current_version: number;
            /** Draft Id */
            draft_id: number | null;
            /** Is Active */
            is_active: boolean;
            /**
             * Joined
             * @default []
             */
            joined: components["schemas"]["JoinedRound"][];
            /** Node Id */
            node_id: number;
        };
        /**
         * CheckRow
         * @description A check in the branch table: its current text and its result in the current round.
         *
         *     `block_lifted` marks a check whose block lifted when its ticket closed: it has no result now, and can be checked.
         *     `holder_id` is who holds the check in the round (none: its pool, or no running round); `allowed_actions` are what the
         *     person who asks may take on it now (`rounds.parts.held_check_actions`).
         */
        CheckRow: {
            /**
             * Allowed Actions
             * @default []
             */
            allowed_actions: ("record_result" | "assign_part" | "take_part" | "give_back_part")[];
            /** Awaiting Retest */
            awaiting_retest: boolean;
            /** Block Lifted */
            block_lifted: boolean;
            /** Blocked By */
            blocked_by: string | null;
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /**
             * Check Type
             * @enum {string}
             */
            check_type: "display" | "required" | "input" | "boundary" | "calculation" | "behavior" | "effect" | "protection" | "permission" | "language" | "exploratory" | "scenario";
            /** Code */
            code: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Element */
            element: string;
            /** First Action */
            first_action: string;
            /** Holder Id */
            holder_id: number | null;
            /** Id */
            id: number;
            /** In Scope */
            in_scope: boolean;
            /** Is Active */
            is_active: boolean;
            /** Languages Recorded */
            languages_recorded: number;
            /** Languages Taken */
            languages_taken: number;
            /** Node Id */
            node_id: number;
            /** Note */
            note: string | null;
            /** Partial */
            partial: boolean;
            /** Result */
            result: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Steps Recorded */
            steps_recorded: number;
            /** Steps Total */
            steps_total: number;
            /** Tested At */
            tested_at: string | null;
            /** Text Changed */
            text_changed: boolean;
            /** Tickets */
            tickets: components["schemas"]["TicketBrief"][];
        };
        /**
         * CheckUpdate
         * @description A request to edit a check. Any change to its text is saved as a new version.
         */
        CheckUpdate: {
            /** Change Note */
            change_note?: string | null;
            /** Change Reason */
            change_reason?: string | null;
            /** Check Kind */
            check_kind?: ("field" | "scenario") | null;
            /** Check Type */
            check_type?: string | null;
            /** Element */
            element?: string | null;
            /** Languages */
            languages?: ("none" | "all" | "some") | null;
            /** Product Language Ids */
            product_language_ids?: number[] | null;
            /** Related Ticket Code */
            related_ticket_code?: string | null;
            /** Steps */
            steps?: components["schemas"]["StepIn"][] | null;
        };
        /**
         * CheckVersionOut
         * @description A version of the check's text.
         */
        CheckVersionOut: {
            /** Change Note */
            change_note: string | null;
            /** Change Reason */
            change_reason: ("unclear" | "wrong_steps" | "screen_changed" | "wording" | "wrong_type" | "other") | null;
            /**
             * Check Type
             * @enum {string}
             */
            check_type: "display" | "required" | "input" | "boundary" | "calculation" | "behavior" | "effect" | "protection" | "permission" | "language" | "exploratory" | "scenario";
            created: components["schemas"]["Stamp"];
            /** Element */
            element: string;
            /** Steps */
            steps: components["schemas"]["StepOut"][];
            /** Version */
            version: number;
        };
        /**
         * CloseReasonLookupOut
         * @description A close reason as a lookup, its code typed by the catalog's list, so the UI keys a table by it.
         */
        CloseReasonLookupOut: {
            /**
             * Code
             * @enum {string}
             */
            code: "fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind";
            /** Is Open */
            is_open: boolean | null;
            /** Kinds */
            kinds: ("bug" | "enhancement" | "feature")[] | null;
            /** Label Ar */
            label_ar: string;
            /** Label En */
            label_en: string;
            /** Prefix */
            prefix: string | null;
            /** Rank */
            rank: number | null;
            /** Tone */
            tone: ("green" | "red" | "amber" | "blue" | "olive" | "grey") | null;
        };
        /**
         * ClosedCount
         * @description How many closed tickets of one kind, priority and severity a section's or branch's page holds.
         *
         *     The page's read sends no closed ticket; these let a kind's tab count its "Closed" and "All" chips under any filter.
         */
        ClosedCount: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** N */
            n: number;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
        };
        /**
         * ClosedTickets
         * @description A page of the closed tickets, newest first; `next_before_id` asks for the page after it.
         */
        ClosedTickets: {
            /** Cards */
            cards: components["schemas"]["BoardCard"][];
            /** Next Before Id */
            next_before_id: number | null;
        };
        /**
         * CodeCount
         * @description A code with a number: the oldest ticket with no activity (in days) or the most reopened ticket (in times).
         */
        CodeCount: {
            /** Code */
            code: string;
            /** N */
            n: number;
        };
        /**
         * CompareOut
         * @description The comparison of two rounds; `same_environment` is false when they checked different environments.
         */
        CompareOut: {
            /** Environment A */
            environment_a: string | null;
            /** Environment B */
            environment_b: string | null;
            round_a: components["schemas"]["RoundBrief"];
            round_b: components["schemas"]["RoundBrief"];
            /** Rounds */
            rounds: components["schemas"]["RoundBrief"][];
            /** Rows */
            rows: components["schemas"]["CompareRow"][];
            /** Same Environment */
            same_environment: boolean;
        };
        /**
         * CompareRow
         * @description A check in the comparison of two rounds: how its result moved, or "same" when it did not.
         *
         *     A check with a result in one round only is "new" (in the later round alone, its `result_a` none) or "gone" (in the
         *     earlier round alone, its `result_b` none). `ticket` is the ticket the later round's result opened, for a regression.
         */
        CompareRow: {
            /**
             * Change
             * @enum {string}
             */
            change: "fixed" | "regression" | "changed" | "new" | "gone" | "same";
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Result A */
            result_a: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            /** Result B */
            result_b: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            ticket: components["schemas"]["TicketBrief"] | null;
        };
        /**
         * Counts
         * @description The result counters of a group of checks in a round.
         */
        Counts: {
            /**
             * Blocked
             * @default 0
             */
            blocked: number;
            /**
             * Failed
             * @default 0
             */
            failed: number;
            /** Last Tested At */
            last_tested_at: string | null;
            /**
             * Na
             * @default 0
             */
            na: number;
            /**
             * Noted
             * @default 0
             */
            noted: number;
            /**
             * Open Tickets
             * @default 0
             */
            open_tickets: number;
            /**
             * Partial
             * @default 0
             */
            partial: number;
            /**
             * Passed
             * @default 0
             */
            passed: number;
            /**
             * Tested
             * @default 0
             */
            tested: number;
            /**
             * Total
             * @default 0
             */
            total: number;
            /**
             * Unclear
             * @default 0
             */
            unclear: number;
        };
        /**
         * Crumb
         * @description One link in a node's path from the section to the branch.
         */
        Crumb: {
            /** Id */
            id: number;
            /** Title */
            title: string;
        };
        /**
         * DraftIds
         * @description The waiting drafts one act answers, whole or not at all.
         */
        DraftIds: {
            /** Ids */
            ids: number[];
        };
        /**
         * DraftLine
         * @description One of the agent's own waiting drafts, read at its place in the tree.
         */
        DraftLine: {
            /** Batch Id */
            batch_id: number;
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /** Check Type */
            check_type: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Element */
            element: string;
            /** Id */
            id: number;
        };
        /**
         * DraftNextBatch
         * @description The person's next waiting batch, with the project its link needs.
         */
        DraftNextBatch: {
            /** Agent Name */
            agent_name: string;
            /** Batch Id */
            batch_id: number;
            /** Drafts */
            drafts: number;
            /** Node Id */
            node_id: number;
            /** Place */
            place: string;
            /** Project Name */
            project_name: string;
            /** Slug */
            slug: string;
            /**
             * Written At
             * Format: date-time
             */
            written_at: string;
        };
        /**
         * DraftOut
         * @description A waiting draft's whole text, as the owner edits it; it has no code until it is accepted.
         */
        DraftOut: {
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /** Check Type */
            check_type: string;
            /** Element */
            element: string;
            /** Id */
            id: number;
            /**
             * Languages
             * @enum {string}
             */
            languages: "none" | "all" | "some";
            /** Product Language Ids */
            product_language_ids: number[];
            /** Related Ticket Code */
            related_ticket_code: string | null;
            /** Steps */
            steps: components["schemas"]["StepIn"][];
        };
        /**
         * DraftPlaceCheck
         * @description An active check at the batch's place, as a line; opening it reads its steps.
         */
        DraftPlaceCheck: {
            /** Check Type */
            check_type: string;
            /** Code */
            code: string;
            /** Element */
            element: string;
        };
        /**
         * DraftReview
         * @description The review page's whole content, in its one read.
         */
        DraftReview: {
            batch: components["schemas"]["DraftReviewBatch"];
            /** Checks */
            checks: components["schemas"]["DraftPlaceCheck"][];
            /** Drafts */
            drafts: components["schemas"]["DraftOut"][];
            next_batch: components["schemas"]["DraftNextBatch"] | null;
            /** Next Code */
            next_code: string;
            /** Rounds */
            rounds: components["schemas"]["DraftRound"][];
        };
        /**
         * DraftReviewBatch
         * @description A waiting batch: its place, its writer and how many drafts it holds.
         */
        DraftReviewBatch: {
            /** Agent Name */
            agent_name: string;
            /** Id */
            id: number;
            /** Left */
            left: number;
            /** Node Id */
            node_id: number;
            /** Path */
            path: string[];
            /** Place */
            place: string;
            /** Project Name */
            project_name: string;
            /**
             * Written At
             * Format: date-time
             */
            written_at: string;
        };
        /**
         * DraftRound
         * @description A running round concerning the batch's place, and who holds the place there.
         */
        DraftRound: {
            /** Chosen */
            chosen: number;
            /** Held By Me */
            held_by_me: boolean;
            /** Holder Name */
            holder_name: string | null;
            /** Id */
            id: number;
            /** Joins */
            joins: boolean;
            /** Number */
            number: number;
            /**
             * Scope
             * @enum {string}
             */
            scope: "tree" | "nodes" | "list";
        };
        /**
         * DraftsAccepted
         * @description The checks an acceptance made, and every running round they joined.
         */
        DraftsAccepted: {
            /** Checks */
            checks: components["schemas"]["CheckOut"][];
            /** Joined */
            joined: components["schemas"]["JoinedRound"][];
        };
        /**
         * EmailChange
         * @description A person's change of their own email, proven by their current password.
         */
        EmailChange: {
            /** Current Password */
            current_password: string;
            /** Email */
            email: string;
        };
        /**
         * EmailConfirmed
         * @description The account's email once its new one is confirmed.
         */
        EmailConfirmed: {
            /** Email */
            email: string;
        };
        /**
         * EmailOffOut
         * @description What a turn-off link did: the address its account's notifications go to, and whether they go now.
         */
        EmailOffOut: {
            /** Email */
            email: string;
            /** On */
            on: boolean;
        };
        /**
         * EmailOnIn
         * @description The admin's "Email on" switch.
         */
        EmailOnIn: {
            /** On */
            on: boolean;
        };
        /**
         * EmailSettings
         * @description The Email part of "Tool settings" (design-system.md § 9.5): its state, the server as read (never the password), what happened.
         *
         *     `failed` counts the messages that failed their tries in the 7 days kept; `tries` is how many a message has;
         *     `removed` the messages the last turn-off removed.
         */
        EmailSettings: {
            /** Admin Email */
            admin_email: string;
            /** Failed */
            failed: number;
            /** Failed At */
            failed_at: string | null;
            /** Failed Reason */
            failed_reason: string | null;
            /** Has Password */
            has_password: boolean;
            /** Host */
            host: string | null;
            last_test: components["schemas"]["MailTest"] | null;
            /** Port */
            port: number;
            /** Removed */
            removed: number;
            /**
             * Security
             * @enum {string}
             */
            security: "starttls" | "ssl" | "none";
            /** Sender */
            sender: string | null;
            /**
             * State
             * @enum {string}
             */
            state: "not_set" | "on" | "off";
            /** Tool Address */
            tool_address: string | null;
            /** Tries */
            tries: number;
            /** Turned Off At */
            turned_off_at: string | null;
            /** User Name */
            user_name: string;
        };
        /**
         * EmailWaiting
         * @description A new email waiting for its link.
         */
        EmailWaiting: {
            /** Email */
            email: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /**
         * EnvironmentIn
         * @description A request to add an environment or to rename one.
         */
        EnvironmentIn: {
            /** Name */
            name: string;
        };
        /**
         * EnvironmentMove
         * @description A request to put an environment before another; null puts it at the end.
         */
        EnvironmentMove: {
            /** Before Id */
            before_id: number | null;
        };
        /**
         * EnvironmentOut
         * @description An environment of the project, as the settings page lists it.
         *
         *     `round_count` is how many rounds checked in it: a page offers "delete" only when it is 0, and "stop" otherwise.
         */
        EnvironmentOut: {
            /** Id */
            id: number;
            /** Is Active */
            is_active: boolean;
            /** Name */
            name: string;
            /** Round Count */
            round_count: number;
        };
        /**
         * FirstRunIn
         * @description A request to create the admin: the setup code, and the account to open.
         */
        FirstRunIn: {
            /** Email */
            email: string;
            /** Name */
            name: string;
            /** Password */
            password: string;
            /** Setup Code */
            setup_code: string;
        };
        /**
         * FirstRunOut
         * @description What the pages outside the frame ask before anyone signs in.
         *
         *     `state` is what the first run asks for: create the admin, or nothing.
         *     `open_sign_up` says whether the sign-in page offers "Create an account".
         *     `email_on` says whether the tool sends email: the forgot pages' words follow it.
         */
        FirstRunOut: {
            /**
             * Email On
             * @default false
             */
            email_on: boolean;
            /**
             * Open Sign Up
             * @default false
             */
            open_sign_up: boolean;
            /**
             * State
             * @enum {string}
             */
            state: "create_admin" | "done";
        };
        /**
         * FixerDoesNotJudge
         * @description A request to turn the fixer-does-not-judge setting on or off for the project.
         */
        FixerDoesNotJudge: {
            /** On */
            on: boolean;
        };
        /**
         * FixerDoesNotJudgeOut
         * @description What turning the fixer-does-not-judge setting on or off did: how many waiting retests moved to the owners.
         */
        FixerDoesNotJudgeOut: {
            /** Retests Moved */
            retests_moved: number;
        };
        /**
         * FixesMonth
         * @description One month of a person's fixes, and of their agents'.
         */
        FixesMonth: {
            /** Agents */
            agents: number;
            /** Mine */
            mine: number;
            /**
             * Month
             * Format: date
             */
            month: string;
        };
        /**
         * FlowOldest
         * @description An open ticket, by its age.
         */
        FlowOldest: {
            /** Age Days */
            age_days: number;
            /** Code */
            code: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Title */
            title: string;
        };
        /**
         * FlowReport
         * @description The tickets' flow.
         */
        FlowReport: {
            /** Came Back */
            came_back: number;
            /** Came Back Percent */
            came_back_percent: number | null;
            choices: components["schemas"]["ReportChoices"];
            /** Closed Count */
            closed_count: number;
            /** Judged */
            judged: number;
            /** Oldest */
            oldest: components["schemas"]["FlowOldest"][];
            /** Severities */
            severities: components["schemas"]["FlowSeverity"][];
            /** Statuses */
            statuses: components["schemas"]["FlowStatus"][];
            /** Weeks */
            weeks: components["schemas"]["FlowWeek"][];
        };
        /**
         * FlowSeverity
         * @description How long a ticket of this severity stayed open, in days.
         */
        FlowSeverity: {
            /** Median Days */
            median_days: number;
            /** P90 Days */
            p90_days: number;
            /**
             * Severity
             * @enum {string}
             */
            severity: "blocker" | "major" | "minor";
        };
        /**
         * FlowStatus
         * @description One open status: how many tickets are in it now, and its share of a ticket's time.
         */
        FlowStatus: {
            /** Open Now */
            open_now: number;
            /** Share Percent */
            share_percent: number;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
        };
        /**
         * FlowWeek
         * @description One week of the tickets' flow, by the date it starts.
         */
        FlowWeek: {
            /** Came Back Percent */
            came_back_percent: number | null;
            /** Closed */
            closed: number;
            /** Opened */
            opened: number;
            /**
             * Start
             * Format: date
             */
            start: string;
        };
        /**
         * FoundAfterRelease
         * @description A bug that reached people (glossary § Found after release). `days_after` counts from the release's release.
         */
        FoundAfterRelease: {
            /** Approximate */
            approximate: boolean;
            /** Code */
            code: string;
            /** Days After */
            days_after: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Release */
            release: string;
            /** Section */
            section: string | null;
            /** Title */
            title: string;
        };
        /**
         * FrameCounts
         * @description What the page frame shows that a save changes, read beside its shell and reloaded by the saves.
         *
         *     What waits in each of the person's projects, the round in view with its counts and actions, the rounds' menu, the
         *     tree with its counts, and the open tickets.
         */
        FrameCounts: {
            /** My Projects */
            my_projects: components["schemas"]["MyProject"][];
            /** Open By Kind */
            open_by_kind: {
                [key: string]: number;
            };
            /** Open Ticket Count */
            open_ticket_count: number;
            round_in_view: components["schemas"]["RoundOut"] | null;
            round_menu: components["schemas"]["RoundMenu"];
            /** Tree */
            tree: components["schemas"]["TreeNode"][];
        };
        /**
         * HeldBy
         * @description Who holds a ticket, as the tickets table's "Held by" shows it.
         *
         *     A person, with whether they are the person who asks and whether they are away; or, while no one holds it, its pool's
         *     owner (`pool_of`).
         */
        HeldBy: {
            /**
             * Away
             * @default false
             */
            away: boolean;
            /** Name */
            name: string | null;
            /** Pool Of */
            pool_of: string | null;
            /**
             * You
             * @default false
             */
            you: boolean;
        };
        /**
         * HeldElsewhere
         * @description Checks of the same branch with no result that an available colleague holds, for "save and next"'s line.
         */
        HeldElsewhere: {
            /** Codes */
            codes: string[];
            /** Name */
            name: string;
        };
        /**
         * Home
         * @description The page "Home": the person's projects by name, their tasks for the day's line, and their stuck work.
         *
         *     What's New is the bell's, a frame read. Each project carries what waits for the person there, no pulse; the
         *     tasks are everything whose ball is theirs, in the lanes of "My tasks".
         */
        Home: {
            /** Projects */
            projects: components["schemas"]["MyProject"][];
            /** Stuck */
            stuck: components["schemas"]["StuckRow"][];
            tasks: components["schemas"]["MyTasks"];
        };
        /**
         * HotSection
         * @description One section's measures in hot spots. `branch` is the branch with the most failures, None for none.
         */
        HotSection: {
            /** Branch */
            branch: string | null;
            /** Checks */
            checks: number;
            /** Failures */
            failures: number;
            /** Heat */
            heat: number;
            /** Id */
            id: number;
            /** Outside */
            outside: number;
            /** Swings */
            swings: number;
            /** Tickets */
            tickets: number;
            /** Title */
            title: string;
        };
        /**
         * HotSpotsReport
         * @description Hot spots: every active section, the hottest first.
         */
        HotSpotsReport: {
            choices: components["schemas"]["ReportChoices"];
            /** Sections */
            sections: components["schemas"]["HotSection"][];
        };
        /**
         * InvitationAccountIn
         * @description What a person with no account gives to create one from an invitation link.
         */
        InvitationAccountIn: {
            /** Email */
            email: string;
            /** Name */
            name: string;
            /** Password */
            password: string;
        };
        /**
         * InvitationLinkOut
         * @description A link just made: the invitation, and its token, shown in this answer alone (only its hash is kept).
         */
        InvitationLinkOut: {
            invitation: components["schemas"]["InvitationOut"];
            /** Token */
            token: string;
        };
        /**
         * InvitationOut
         * @description An invitation as the project's owners see it.
         *
         *     `invited_name` and `invited_email` are null for a link; `state` is "waiting", or "expired" for one whose seven days
         *     passed. `email`: sent by email to `invited_email`, with or without an account.
         */
        InvitationOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Created By Name */
            created_by_name: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Id */
            id: number;
            /** Invited Email */
            invited_email: string | null;
            /** Invited Name */
            invited_name: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "account" | "link" | "email";
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /**
             * State
             * @enum {string}
             */
            state: "waiting" | "expired";
        };
        /**
         * InvitationPage
         * @description What a link shows before it is used: the project and the roles it brings a person in with, and who asks.
         */
        InvitationPage: {
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Invited By Name */
            invited_by_name: string;
            /** Project Name */
            project_name: string;
            /** Project Slug */
            project_slug: string;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
        };
        /**
         * InviteByLinkIn
         * @description A request to make an invitation link, for a person with no account, with these roles.
         */
        InviteByLinkIn: {
            /** Roles */
            roles: string[];
        };
        /**
         * InviteIn
         * @description A request to invite the person whose account has this email, with these roles.
         */
        InviteIn: {
            /** Email */
            email: string;
            /** Roles */
            roles: string[];
        };
        /**
         * Joined
         * @description The project a person just joined, so the UI opens it.
         */
        Joined: {
            /** Project Slug */
            project_slug: string;
        };
        /**
         * JoinedRound
         * @description A running round the act's checks joined, whoever holds them: its number and how many.
         */
        JoinedRound: {
            /** Checks */
            checks: number;
            /** Round */
            round: number;
        };
        /**
         * KindCount
         * @description A kind tab's counter: its open tickets, and the urgent ones among them.
         */
        KindCount: {
            /**
             * Open
             * @default 0
             */
            open: number;
            /**
             * Urgent
             * @default 0
             */
            urgent: number;
        };
        /**
         * KindMonitor
         * @description A kind's row in the tickets monitor, with every number aggregated in SQL.
         *
         *     closed maps close reason to count in the last 30 days ("unclassified" for what closed before the reasons existed),
         *     and fix_days is the mean days open until "fixed" in the same window.
         */
        KindMonitor: {
            /** Closed */
            closed: {
                [key: string]: number;
            };
            /** Fix Days */
            fix_days: number | null;
            /**
             * Open
             * @default 0
             */
            open: number;
            /**
             * Reopened
             * @default 0
             */
            reopened: number;
            reopened_top: components["schemas"]["CodeCount"] | null;
            /**
             * Stale
             * @default 0
             */
            stale: number;
            stale_oldest: components["schemas"]["CodeCount"] | null;
            /**
             * Urgent
             * @default 0
             */
            urgent: number;
        };
        /**
         * Lane
         * @description A lane of the board, as the open ticket's strip draws it: a status and its tickets in the board's order.
         */
        Lane: {
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Tickets */
            tickets: components["schemas"]["LaneTicket"][];
        };
        /**
         * LaneTicket
         * @description A ticket as a chip of the strip: its code, its title, and whether it is in the person's My tasks.
         */
        LaneTicket: {
            /** Code */
            code: string;
            /**
             * Mine
             * @default false
             */
            mine: boolean;
            /** Title */
            title: string;
        };
        /**
         * LastProjectIn
         * @description The project a person opened, kept as the one their next sign-in lands on.
         */
        LastProjectIn: {
            /** Slug */
            slug: string;
        };
        /**
         * Library
         * @description The library in one read.
         *
         *     It holds the tree, the place chosen and its checks, the coverage of every place by type, and the chosen check's text.
         *
         *     `place` is null for the project's root. `coverage` is {node id: {check type: count}} for every node's direct checks.
         *     `next_code` is the code a new check of the place chosen takes, peeked and not taken; none at the root.
         *     `panel` is the place's prerequisites panel, read only when it is asked for; `root_prerequisites` is the
         *     project's own active prerequisites, which the root line marks.
         */
        Library: {
            check: components["schemas"]["CheckDetail"] | null;
            /** Checks */
            checks: components["schemas"]["LibraryCheck"][];
            /** Coverage */
            coverage: {
                [key: string]: {
                    [key: string]: number;
                };
            };
            /**
             * Drafts
             * @default []
             */
            drafts: components["schemas"]["DraftLine"][];
            /** Next Code */
            next_code: string | null;
            /** Nodes */
            nodes: components["schemas"]["LibraryNode"][];
            panel: components["schemas"]["PlacePanel"] | null;
            /** Place */
            place: number | null;
            /**
             * Root Prerequisites
             * @default 0
             */
            root_prerequisites: number;
        };
        /**
         * LibraryCheck
         * @description A check of the place chosen, as a line of the checks' column.
         */
        LibraryCheck: {
            /**
             * Check Kind
             * @enum {string}
             */
            check_kind: "field" | "scenario";
            /**
             * Check Type
             * @enum {string}
             */
            check_type: "display" | "required" | "input" | "boundary" | "calculation" | "behavior" | "effect" | "protection" | "permission" | "language" | "exploratory" | "scenario";
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Is Active */
            is_active: boolean;
            /** Marks */
            marks: ("question" | "edited" | "never" | "disabled")[];
            /** Steps */
            steps: number;
            /** Version */
            version: number;
            /**
             * Written At
             * Format: date-time
             */
            written_at: string;
        };
        /**
         * LibraryNode
         * @description A line of the library's tree: a section, a branch or a sub-branch, its checks and prerequisites' counts.
         */
        LibraryNode: {
            /** Checks */
            checks: number;
            /** Code Prefix */
            code_prefix: string | null;
            /** Depth */
            depth: number;
            /** Description */
            description: string | null;
            /** Id */
            id: number;
            /** Is Active */
            is_active: boolean;
            /** Parent Id */
            parent_id: number | null;
            /** Prerequisites */
            prerequisites: number;
            /** Title */
            title: string;
        };
        /**
         * LookupOut
         * @description A lookup value.
         *
         *     Its code, its two names (the UI shows its language's name), its colour, and the code prefix for ticket kinds.
         */
        LookupOut: {
            /** Code */
            code: string;
            /** Is Open */
            is_open: boolean | null;
            /** Kinds */
            kinds: ("bug" | "enhancement" | "feature")[] | null;
            /** Label Ar */
            label_ar: string;
            /** Label En */
            label_en: string;
            /** Prefix */
            prefix: string | null;
            /** Rank */
            rank: number | null;
            /** Tone */
            tone: ("green" | "red" | "amber" | "blue" | "olive" | "grey") | null;
        };
        /**
         * Lookups
         * @description Every lookup table in one response.
         *
         *     The results and the close reasons type their codes, for the UI's tables keyed by them; the other lists keep a
         *     plain code until a table of the UI is keyed by one.
         */
        Lookups: {
            /** Change Reasons */
            change_reasons: components["schemas"]["LookupOut"][];
            /** Check Types */
            check_types: components["schemas"]["LookupOut"][];
            /** Close Reasons */
            close_reasons: components["schemas"]["CloseReasonLookupOut"][];
            /** Priorities */
            priorities: components["schemas"]["LookupOut"][];
            /** Results */
            results: components["schemas"]["ResultLookupOut"][];
            /** Severities */
            severities: components["schemas"]["SeverityLookupOut"][];
            /** Ticket Kinds */
            ticket_kinds: components["schemas"]["LookupOut"][];
            /** Ticket Statuses */
            ticket_statuses: components["schemas"]["LookupOut"][];
        };
        /**
         * MailServerIn
         * @description The mail server and the tool's address the admin saves; a password left out keeps the saved one.
         */
        MailServerIn: {
            /** Host */
            host: string;
            /** Password */
            password?: string | null;
            /** Port */
            port: number;
            /**
             * Security
             * @enum {string}
             */
            security: "starttls" | "ssl" | "none";
            /** Sender */
            sender: string;
            /** Tool Address */
            tool_address: string;
            /**
             * User Name
             * @default
             */
            user_name?: string;
        };
        /**
         * MailTest
         * @description The last test message: when, to which address, and the reason it failed (None: it arrived).
         */
        MailTest: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Failure */
            failure: string | null;
            /** To */
            to: string;
        };
        /**
         * MapBranch
         * @description A row of the map: a branch (depth 1), a sub-branch (depth 2), or a section's own checks (`own`).
         */
        MapBranch: {
            counts: components["schemas"]["Counts"];
            /** Depth */
            depth: number;
            /** Id */
            id: number;
            /** In Round */
            in_round: number;
            /** In Scope */
            in_scope: number;
            /** Is Active */
            is_active: boolean;
            /**
             * Mine
             * @default 0
             */
            mine: number;
            /** Own */
            own: boolean;
            /**
             * Pool
             * @default 0
             */
            pool: number;
            prerequisites: components["schemas"]["PrerequisiteMark"] | null;
            /** Title */
            title: string;
            /** Total */
            total: number;
        };
        /**
         * MapSection
         * @description A section of the map, with its rows.
         */
        MapSection: {
            /** Branch Count */
            branch_count: number;
            counts: components["schemas"]["Counts"];
            /** Id */
            id: number;
            /** In Round */
            in_round: number;
            /** In Scope */
            in_scope: number;
            /** Is Active */
            is_active: boolean;
            /**
             * Mine
             * @default 0
             */
            mine: number;
            /** Open Bugs */
            open_bugs: number;
            /**
             * Pool
             * @default 0
             */
            pool: number;
            prerequisites: components["schemas"]["PrerequisiteMark"] | null;
            /** Rows */
            rows: components["schemas"]["MapBranch"][];
            /** Title */
            title: string;
            /** Total */
            total: number;
        };
        /**
         * MapTile
         * @description A check of the round's map: what its tile draws, and its title, the tile's name.
         *
         *     The hover card reads the rest when it opens (`TileCardFacts`). `in_round` is false for a check out of the round's
         *     scope or under a disabled place: its tile is dimmed and dotted. `mine` and `pool` say it is the viewer's or no one's.
         *     `dot` is the tone of its open ticket's mark: "retest" while one awaits a retest, "info" while one needs info, "open"
         *     for any other open one.
         */
        MapTile: {
            /** Code */
            code: string;
            /** Dot */
            dot: ("retest" | "info" | "open") | null;
            /** In Round */
            in_round: boolean;
            /** Mine */
            mine: boolean;
            /** Partial */
            partial: boolean;
            /** Pool */
            pool: boolean;
            /** Result */
            result: ("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null;
            /** Title */
            title: string;
        };
        /**
         * MeOut
         * @description The person signed in: their profile, and whether they are the admin.
         *
         *     `key` is the person's stable name in the tool's answers, the one a timeline event carries as `done_by_key`.
         */
        MeOut: {
            /** Agents */
            agents: number;
            /** Email */
            email: string;
            /**
             * Email On
             * @default false
             */
            email_on: boolean;
            email_waiting: components["schemas"]["EmailWaiting"] | null;
            /** Id */
            id: number;
            /** Is Admin */
            is_admin: boolean;
            /** Key */
            key: string;
            /**
             * Lang
             * @enum {string}
             */
            lang: "en" | "ar";
            /** Last Project */
            last_project: string | null;
            /** Name */
            name: string;
            /** Notify Every */
            notify_every: number | null;
            /** Projects */
            projects: number;
            /** Stall Days */
            stall_days: number;
            /** Time Zone */
            time_zone: string;
            /** Time Zone Picked */
            time_zone_picked: boolean;
            /** Tool Address */
            tool_address: string | null;
        };
        /**
         * MemberHolds
         * @description What a member holds now.
         *
         *     `tickets` are the codes of the open tickets they hold (a fix, a question or a retest that waits for them), and
         *     `checks` how many checks of the running rounds wait in their queue. The owner's "Set away" dialog lists it.
         */
        MemberHolds: {
            /**
             * Checks
             * @default 0
             */
            checks: number;
            /**
             * Tickets
             * @default []
             */
            tickets: string[];
        };
        /**
         * MemberOut
         * @description A member of the project with their roles; an agent is named with its owner, and carries who that is.
         *
         *     `email` is a human's account email (an agent has none). `last_active_at` is the last use of a human's session or of
         *     an agent's token, null for a person who never used one. `suspended` marks a human whose account the admin suspended.
         *     `away_since` is when the member went away; null while they are available. `allowed_actions` are what the
         *     person who asks may do about this member now, and `assignable_to` the work this member can be assigned.
         */
        MemberOut: {
            /**
             * Allowed Actions
             * @default []
             */
            allowed_actions: ("change_roles" | "remove_member" | "remove_my_agent" | "set_member_away" | "leave_project")[];
            /**
             * Assignable To
             * @default []
             */
            assignable_to: ("fix" | "test")[];
            /** Away Since */
            away_since: string | null;
            /** Email */
            email: string | null;
            /**
             * @default {
             *       "checks": 0,
             *       "tickets": []
             *     }
             */
            holds: components["schemas"]["MemberHolds"];
            /** Id */
            id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "human" | "agent";
            /** Last Active At */
            last_active_at: string | null;
            /** Name */
            name: string;
            /** Owner Id */
            owner_id: number | null;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /**
             * Suspended
             * @default false
             */
            suspended: boolean;
        };
        /**
         * Members
         * @description The members of a project, and the owner grants that wait for an answer.
         */
        Members: {
            /**
             * Invitations
             * @default []
             */
            invitations: components["schemas"]["InvitationOut"][];
            /** Members */
            members: components["schemas"]["MemberOut"][];
            /** Owner Grants */
            owner_grants: components["schemas"]["OwnerGrantOut"][];
        };
        /**
         * MyInvitation
         * @description An invitation into the account of the person signed in, with the project it brings them to.
         */
        MyInvitation: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Id */
            id: number;
            /** Invited By Name */
            invited_by_name: string;
            /** Project Name */
            project_name: string;
            /** Project Slug */
            project_slug: string;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
        };
        /**
         * MyPerformance
         * @description A member's own numbers, their agents', and their fixes each month.
         */
        MyPerformance: {
            /** Cards */
            cards: components["schemas"]["TeamCard"][];
            /** Months */
            months: components["schemas"]["FixesMonth"][];
        };
        /**
         * MyProject
         * @description A project of the person signed in: their roles in it, and how many rows of their "My tasks" wait there.
         */
        MyProject: {
            /**
             * Away
             * @default false
             */
            away: boolean;
            /** Description */
            description: string | null;
            /** Last Opened At */
            last_opened_at: string | null;
            /** Name */
            name: string;
            pulse: components["schemas"]["ProjectPulse"] | null;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /** Slug */
            slug: string;
            /** Waiting */
            waiting: number;
        };
        /**
         * MyProjects
         * @description The projects of the person signed in, and the slug of the one they opened last, where a sign-in lands.
         */
        MyProjects: {
            /**
             * Invitations
             * @default []
             */
            invitations: components["schemas"]["MyInvitation"][];
            /** Last Project */
            last_project: string | null;
            /** Projects */
            projects: components["schemas"]["MyProject"][];
        };
        /**
         * MyTasks
         * @description Everything whose ball is the person's, across their projects.
         *
         *     Each project, in slug order, those with nothing waiting included.
         */
        MyTasks: {
            /** Projects */
            projects: components["schemas"]["TaskProject"][];
        };
        /**
         * NameOwnerIn
         * @description Whom the admin names as owner: a member by their id, or a person from outside the project by their email.
         */
        NameOwnerIn: {
            /** Email */
            email?: string | null;
            /** Person Id */
            person_id?: number | null;
        };
        /**
         * NewPasswordIn
         * @description The new password a reset link sets.
         */
        NewPasswordIn: {
            /** Password */
            password: string;
        };
        /**
         * NewTicketAt
         * @description Where a "note" opens a new ticket in one product language of a check: the server's rule as a table (`opens_new_ticket`).
         *
         *     `without_step` is a note with no bad step (a field check, or a scenario whose steps are all "pass" or "not
         *     applicable"); `steps` are the step numbers whose bad result opens one. The check page asks for the ticket's kind by
         *     it, so the page holds no copy of the rule.
         */
        NewTicketAt: {
            /** Product Language Id */
            product_language_id: number | null;
            /** Steps */
            steps: number[];
            /** Without Step */
            without_step: boolean;
        };
        /**
         * NextTarget
         * @description Where "save and next" goes: an unchecked check in the current round.
         *
         *     It is in the same branch (same_node), or in another branch under the same parent, and then the button says by name
         *     that it moves to another branch. No target means "save and exit".
         */
        NextTarget: {
            /** Code */
            code: string;
            /** Node Id */
            node_id: number;
            /** Node Title */
            node_title: string;
            /** Same Node */
            same_node: boolean;
        };
        /**
         * NodeCreate
         * @description A request to create a top section (no parent, with a prefix) or a branch under a parent (it inherits the prefix).
         */
        NodeCreate: {
            /** Code Prefix */
            code_prefix?: string | null;
            /** Description */
            description?: string | null;
            /** Icon */
            icon?: string | null;
            /** Parent Id */
            parent_id?: number | null;
            /**
             * Position
             * @default last
             */
            position?: ("first" | "last") | number;
            /** Title */
            title: string;
        };
        /**
         * NodeDetail
         * @description A section or branch page in one call.
         *
         *     The node, its path, the places below it, its open and deferred tickets and its prerequisites, and no check but the open place's first
         *     window: `open` is the place open on arrival, none for a node with no check. `chips` is each
         *     result chip's count over the node and every place under it; `checks_total` every check there. `in_round`, `mine`
         *     and `pool` are the round's checks there, the person's and the pool's, from the balances; `held_left` those not
         *     finished that someone other than the person holds. `own` is the node's own place, as a child's row.
         */
        NodeDetail: {
            /** Checks Total */
            checks_total: number;
            /** Children */
            children: components["schemas"]["PlaceRow"][];
            /** Chips */
            chips: {
                [key: string]: number;
            };
            /** Closed Counts */
            closed_counts: components["schemas"]["ClosedCount"][];
            /** Code Prefix */
            code_prefix: string;
            counts: components["schemas"]["Counts"];
            created: components["schemas"]["Stamp"];
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            /** Description */
            description: string | null;
            /** Held Left */
            held_left: number;
            /** Icon */
            icon: string | null;
            /** Id */
            id: number;
            /** In Round */
            in_round: number;
            /** Is Active */
            is_active: boolean;
            /**
             * Joined
             * @default []
             */
            joined: components["schemas"]["JoinedRound"][];
            /** Mine */
            mine: number;
            /** Next Check Code */
            next_check_code: string;
            /** Next Untested Code */
            next_untested_code: string | null;
            open: components["schemas"]["PlaceChecks"] | null;
            own: components["schemas"]["PlaceRow"];
            /** Parent Id */
            parent_id: number | null;
            /** Pool */
            pool: number;
            /** Prerequisites */
            prerequisites: components["schemas"]["PrerequisiteGroup"][];
            /** Ticket Counts */
            ticket_counts: {
                [key: string]: components["schemas"]["KindCount"];
            };
            /** Tickets */
            tickets: components["schemas"]["TicketRow"][];
            /** Title */
            title: string;
            updated: components["schemas"]["Stamp"] | null;
        };
        /**
         * NodeOut
         * @description A node after a command changed it: what it is now, and nothing about the page. Commands answer with it.
         *
         *     The prefix is its section's, as on the node page: the one its checks' codes take.
         */
        NodeOut: {
            /** Code Prefix */
            code_prefix: string;
            /** Id */
            id: number;
            /** Is Active */
            is_active: boolean;
            /**
             * Joined
             * @default []
             */
            joined: components["schemas"]["JoinedRound"][];
            /** Parent Id */
            parent_id: number | null;
            /** Title */
            title: string;
        };
        /**
         * NodeUpdate
         * @description A request to edit a node. The prefix cannot change, since the check codes are built on it.
         */
        NodeUpdate: {
            /** Description */
            description?: string | null;
            /** Icon */
            icon?: string | null;
            /** Position */
            position?: ("first" | "last") | number | null;
            /** Title */
            title?: string | null;
        };
        /**
         * NotificationFacts
         * @description What a pools line of the bell tells, each fact typed; a fact its kind does not carry is None.
         *
         *     Written as JSON in the line's `detail` by `bell.detail`, read back by the bell's page (`views/bell.py`), and
         *     worded by the UI in the person's language.
         */
        NotificationFacts: {
            /** Attachments */
            attachments: number | null;
            /** Batch Id */
            batch_id: number | null;
            /** Checks */
            checks: number | null;
            /** Code */
            code: string | null;
            /** Excerpt */
            excerpt: string | null;
            /** Node Id */
            node_id: number | null;
            /** Place */
            place: string | null;
            /** Reason */
            reason: string | null;
            /** Round */
            round: number | null;
            /** Round Id */
            round_id: number | null;
            /** Since */
            since: string | null;
            /** Tickets */
            tickets: number | null;
            /** What */
            what: ("fix" | "question" | "retest") | null;
            /** Why */
            why: ("not_fixed" | "not_done" | "reopened" | "left" | "lost_role") | null;
        };
        /**
         * NotificationOut
         * @description One line of the bell: what a person did, in which project, and whether it still asks an answer.
         *
         *     `subject_id` is the invitation or the owner grant the line asks an answer for; `needs_answer` is false once it was
         *     answered, cancelled or expired. `done_by_name` is the person who did it. For the admin's acts on an account,
         *     `subject_name` is the person whose account it is. `roles` are the roles a line about roles carries
         *     (`catalog.ROLE_LINE_KINDS`), empty for the others; `transfer` is true for an owner grant that is a transfer;
         *     `facts` are a pools line's (`catalog.POOL_LINE_KINDS`), a ticket's line's (`catalog.TICKET_LINE_KINDS`) or an agent's stall's (`agent_stalled`), None for the others.
         */
        NotificationOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Done By Kind
             * @enum {string}
             */
            done_by_kind: "human" | "agent";
            /** Done By Name */
            done_by_name: string;
            facts: components["schemas"]["NotificationFacts"] | null;
            /** Id */
            id: number;
            /**
             * Important
             * @default false
             */
            important: boolean;
            /**
             * Kind
             * @enum {string}
             */
            kind: "invitation" | "invitation_accepted" | "invitation_declined" | "owner_grant" | "owner_grant_accepted" | "owner_grant_declined" | "roles_changed" | "account_suspended" | "account_suspended_removed" | "account_removed" | "reset_link_asked" | "parts_assigned" | "checks_joined" | "ticket_assigned" | "parts_given_back" | "ticket_given_back" | "taken_while_away" | "set_away" | "ticket_in_your_pool" | "ticket_back" | "work_returned" | "ticket_paused" | "ticket_resumed" | "drafts_written" | "retests_to_assign" | "ticket_comment" | "ticket_reply" | "ticket_ready" | "ticket_closed" | "mentioned" | "asked_you" | "agent_stalled";
            /** Needs Answer */
            needs_answer: boolean;
            /** Project Name */
            project_name: string | null;
            /** Project Slug */
            project_slug: string | null;
            /** Read At */
            read_at: string | null;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /** Subject Id */
            subject_id: number | null;
            /** Subject Name */
            subject_name: string | null;
            /** Ticket Title */
            ticket_title: string | null;
            /** Transfer */
            transfer: boolean;
            /**
             * Urgent
             * @default false
             */
            urgent: boolean;
            /**
             * Waits For Reply
             * @default false
             */
            waits_for_reply: boolean;
        };
        /**
         * Notifications
         * @description The newest notifications of the person signed in, across all their projects, and how many are unread.
         */
        Notifications: {
            /**
             * Invitations Waiting
             * @default 0
             */
            invitations_waiting: number;
            /** Notifications */
            notifications: components["schemas"]["NotificationOut"][];
            /** Unread */
            unread: number;
        };
        /**
         * NotificationsRead
         * @description The notifications to mark read; none named marks every unread one.
         */
        NotificationsRead: {
            /** Ids */
            ids?: number[] | null;
        };
        /**
         * NotifyEveryIn
         * @description How often the person's notifications are emailed, in minutes: 15, 30, 60, 360 or 720; None is off.
         */
        NotifyEveryIn: {
            /** Every */
            every: number | null;
        };
        /**
         * OpenSignUpIn
         * @description The admin's choice of open sign-up.
         */
        OpenSignUpIn: {
            /** Open Sign Up */
            open_sign_up: boolean;
        };
        /**
         * OverviewOwner
         * @description An owner of a project, as the projects overview names them.
         */
        OverviewOwner: {
            /** Name */
            name: string;
            /** Suspended */
            suspended: boolean;
        };
        /**
         * OwnerCandidate
         * @description A member the admin may name as the owner of a project with none: a human whose account is active.
         */
        OwnerCandidate: {
            /** Email */
            email: string;
            /** Name */
            name: string;
            /** Person Id */
            person_id: number;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
        };
        /**
         * OwnerGrantIn
         * @description A request to offer the owner role to a member; `drop_mine` makes it a transfer.
         */
        OwnerGrantIn: {
            /**
             * Drop Mine
             * @default false
             */
            drop_mine?: boolean;
        };
        /**
         * OwnerGrantOut
         * @description An owner grant that waits for the member's answer, as the project's members see it.
         */
        OwnerGrantOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Drop Mine */
            drop_mine: boolean;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Granted By Id */
            granted_by_id: number;
            /** Granted By Name */
            granted_by_name: string;
            /** Id */
            id: number;
            /** Person Id */
            person_id: number;
            /** Person Name */
            person_name: string;
        };
        /**
         * PartAssign
         * @description A place of a running round, and the tester it is assigned to.
         */
        PartAssign: {
            /** Check Code */
            check_code?: string | null;
            /** Check Codes */
            check_codes?: string[];
            /** Node Id */
            node_id?: number | null;
            /** Person Id */
            person_id: number;
        };
        /**
         * PartGiveBack
         * @description A place of one's queue given back to the round's pool, and why.
         */
        PartGiveBack: {
            /** Check Code */
            check_code?: string | null;
            /** Check Codes */
            check_codes?: string[];
            /** Node Id */
            node_id?: number | null;
            /** Reason */
            reason: string;
        };
        /**
         * PartIn
         * @description A place of a running round: a section or branch (`node_id`), one check (`check_code`), or neither for the whole round.
         *
         *     Or several checks picked one by one (`check_codes`), each moved alone.
         */
        PartIn: {
            /** Check Code */
            check_code?: string | null;
            /** Check Codes */
            check_codes?: string[];
            /** Node Id */
            node_id?: number | null;
        };
        /**
         * PartialRow
         * @description A partial check in a round report: its current text and how far its steps got (the languages left are apart).
         */
        PartialRow: {
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Steps Recorded */
            steps_recorded: number;
            /** Steps Total */
            steps_total: number;
        };
        /**
         * PasswordChange
         * @description A person's change of their own password, proven by the current one.
         */
        PasswordChange: {
            /** Current Password */
            current_password: string;
            /** New Password */
            new_password: string;
        };
        /**
         * PauseOut
         * @description A ticket's pause: when, by whom (an agent's own name, `by_kind` "agent"), why, and where it reached.
         */
        PauseOut: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** By */
            by: string;
            /**
             * By Kind
             * @enum {string}
             */
            by_kind: "human" | "agent";
            /** Reached */
            reached: string;
            /** Reason */
            reason: string;
        };
        /**
         * PersonOut
         * @description A member of the project, with the roles they hold in it; an agent is named with its owner.
         *
         *     `away` says the member is away in the project.
         */
        PersonOut: {
            /**
             * Assignable To
             * @default []
             */
            assignable_to: ("fix" | "test")[];
            /**
             * Away
             * @default false
             */
            away: boolean;
            /** Id */
            id: number;
            /** Key */
            key: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "human" | "agent";
            /** Name */
            name: string;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
        };
        /**
         * PlaceChecks
         * @description A window of one place's checks on a section's or branch's page: the chip and the scope keep them, in tree order.
         *
         *     `total` is how many the chip and the scope keep there; `offset` the index of the first row here.
         */
        PlaceChecks: {
            /** Node Id */
            node_id: number;
            /** Offset */
            offset: number;
            /** Rows */
            rows: components["schemas"]["CheckRow"][];
            /** Total */
            total: number;
        };
        /**
         * PlaceClosedTickets
         * @description A page of a section's or branch's closed tickets of one kind, newest closed first.
         *
         *     `next_before_id` asks for the page after it.
         */
        PlaceClosedTickets: {
            /** Next Before Id */
            next_before_id: number | null;
            /** Rows */
            rows: components["schemas"]["TicketRow"][];
        };
        /**
         * PlacePanel
         * @description A place of the library with its prerequisites.
         *
         *     The place is the project (`node` null) or a section, branch or sub-branch; the panel holds its words and counts, its
         *     own prerequisites and those it inherits.
         */
        PlacePanel: {
            /** Branches */
            branches: number;
            /** Checks */
            checks: number;
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            /** Description */
            description: string | null;
            /** Groups */
            groups: components["schemas"]["PrerequisiteGroup"][];
            node: components["schemas"]["NodeOut"] | null;
        };
        /**
         * PlaceRow
         * @description A branch or sub-branch below the node of a node page, as the branches' table draws its row.
         *
         *     `depth` is the place's depth in the tree (a branch 1, a sub-branch 2). `counts` are the place's own checks', not its
         *     subtree's: a sub-branch has a row of its own. `checks` is every check at the place, active or not. `in_scope` is how
         *     many the round counts there, the sum of its balances' totals. `mine` and `pool` are those the person holds and those
         *     the pool holds, from the same balances.
         */
        PlaceRow: {
            /**
             * Checks
             * @default 0
             */
            checks: number;
            counts: components["schemas"]["Counts"];
            /** Depth */
            depth: number;
            /** Id */
            id: number;
            /**
             * In Scope
             * @default 0
             */
            in_scope: number;
            /** Is Active */
            is_active: boolean;
            /**
             * Mine
             * @default 0
             */
            mine: number;
            /**
             * Pool
             * @default 0
             */
            pool: number;
            prerequisites: components["schemas"]["PrerequisiteMark"] | null;
            /** Title */
            title: string;
        };
        /**
         * PrerequisiteGroup
         * @description The prerequisites one place gives a node: the node's own, or an ancestor's, which it inherits.
         *
         *     `place` names the place they were written on, and is null for the project's own, which reaches every section; `own` is true for the node's own group; `reaches` is how many active checks the place has under it.
         */
        PrerequisiteGroup: {
            /** Own */
            own: boolean;
            place: components["schemas"]["Crumb"] | null;
            /** Prerequisites */
            prerequisites: components["schemas"]["PrerequisiteOut"][];
            /**
             * Reaches
             * @default 0
             */
            reaches: number;
        };
        /**
         * PrerequisiteIn
         * @description A prerequisite in a request.
         */
        PrerequisiteIn: {
            /** Location */
            location?: string | null;
            /** Reason */
            reason?: string | null;
            /** Title */
            title: string;
        };
        /**
         * PrerequisiteMark
         * @description A place's prerequisites as the map marks them: how many are ticked in the round, of how many.
         */
        PrerequisiteMark: {
            /** Ticked */
            ticked: number;
            /** Total */
            total: number;
        };
        /**
         * PrerequisiteOut
         * @description A prerequisite and whether it is ticked in the current round.
         */
        PrerequisiteOut: {
            /** Id */
            id: number;
            /** Is Active */
            is_active: boolean;
            /** Location */
            location: string | null;
            /** Reason */
            reason: string | null;
            /** Ticked */
            ticked: boolean;
            /** Title */
            title: string;
        };
        /**
         * PrerequisiteTick
         * @description A request to tick or untick a prerequisite in the current round.
         */
        PrerequisiteTick: {
            /** Ticked */
            ticked: boolean;
        };
        /**
         * ProductLanguageIn
         * @description A request to add a product language or to rename one.
         */
        ProductLanguageIn: {
            /** Name */
            name: string;
        };
        /**
         * ProductLanguageMove
         * @description A request to put a product language before another; null puts it at the end.
         */
        ProductLanguageMove: {
            /** Before Id */
            before_id: number | null;
        };
        /**
         * ProductLanguageOut
         * @description A product language of the project, as the settings page lists it.
         *
         *     `in_use` says the page offers "disable", not "delete"; `check_count` is how many active checks are checked in it.
         */
        ProductLanguageOut: {
            /** Check Count */
            check_count: number;
            /** Id */
            id: number;
            /** In Use */
            in_use: boolean;
            /** Is Active */
            is_active: boolean;
            /** Name */
            name: string;
        };
        /**
         * ProfileUpdate
         * @description A person's change of their own name, UI language, stall days and time zone.
         */
        ProfileUpdate: {
            /**
             * Lang
             * @enum {string}
             */
            lang: "en" | "ar";
            /** Name */
            name: string;
            /** Stall Days */
            stall_days: number;
            /** Time Zone */
            time_zone: string | null;
        };
        /**
         * ProjectCreate
         * @description A request to create a project.
         */
        ProjectCreate: {
            /** Description */
            description?: string | null;
            /** Name */
            name: string;
            /** Repo Url */
            repo_url?: string | null;
            /** Slug */
            slug: string;
        };
        /**
         * ProjectName
         * @description A project named by its slug and its name, no more.
         */
        ProjectName: {
            /** Name */
            name: string;
            /** Slug */
            slug: string;
        };
        /**
         * ProjectOut
         * @description A project's row in the list.
         *
         *     `repo_url` is the link of its code repo, null when it names none: the agent finds the code by it.
         */
        ProjectOut: {
            /** Check Count */
            check_count: number;
            /** Description */
            description: string | null;
            /** Fixer Does Not Judge */
            fixer_does_not_judge: boolean;
            /** Name */
            name: string;
            /** Open Ticket Count */
            open_ticket_count: number;
            /** Repo Url */
            repo_url: string | null;
            /** Slug */
            slug: string;
        };
        /**
         * ProjectOverview
         * @description A project as the admin sees it: its name, owners, member count and size, never its content (ADR 0006).
         *
         *     `named_owner` is the person the admin named, while their owner grant waits for an answer.
         */
        ProjectOverview: {
            /** Attachment Bytes */
            attachment_bytes: number;
            /** Has Active Owner */
            has_active_owner: boolean;
            /** Member Count */
            member_count: number;
            /** Name */
            name: string;
            /** Named Owner */
            named_owner: string | null;
            /** Owners */
            owners: components["schemas"]["OverviewOwner"][];
            /** Row Count */
            row_count: number;
            /** Slug */
            slug: string;
        };
        /**
         * ProjectPulse
         * @description A project's pulse on "My projects".
         *
         *     The person's round in view there and how far it came, and the project's open and urgent tickets.
         */
        ProjectPulse: {
            /**
             * Open Blocker
             * @default 0
             */
            open_blocker: number;
            /**
             * Open Major
             * @default 0
             */
            open_major: number;
            /**
             * Open Minor
             * @default 0
             */
            open_minor: number;
            /** Open Tickets */
            open_tickets: number;
            release: components["schemas"]["PulseRelease"] | null;
            /** Round Number */
            round_number: number | null;
            /** Round Title */
            round_title: string | null;
            /** Tested */
            tested: number;
            /** Total */
            total: number;
            /** Urgent Tickets */
            urgent_tickets: number;
        };
        /**
         * ProjectSettings
         * @description What the settings page reads: the project's environments and product languages.
         */
        ProjectSettings: {
            /** Environments */
            environments: components["schemas"]["EnvironmentOut"][];
            /** Product Languages */
            product_languages: components["schemas"]["ProductLanguageOut"][];
        };
        /**
         * ProjectUpdate
         * @description A request to set the link of the project's code repo; null or empty clears it.
         */
        ProjectUpdate: {
            /** Repo Url */
            repo_url?: string | null;
        };
        /**
         * PulseRelease
         * @description A project's nearest open release on Home: its name, its target date and the verdict that counts (design-system.md § 9.1).
         */
        PulseRelease: {
            /** Name */
            name: string;
            /** Target Date */
            target_date: string | null;
            /** Verdict */
            verdict: ("ready" | "not_ready") | null;
        };
        /**
         * QualityRegression
         * @description A check that regressed in the last round.
         */
        QualityRegression: {
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Environment */
            environment: string | null;
            /** Round Number */
            round_number: number;
            /** Section */
            section: string | null;
        };
        /**
         * QualityReport
         * @description The project and its quality: the rounds oldest first, the last one's regressions, and what reached people.
         *
         *     The two lists hold their first 50; the last round's `regressions` is its list's total, and `found_after_release_total`
         *     and `found_after_release_approximate` count the whole of the other.
         */
        QualityReport: {
            choices: components["schemas"]["ReportChoices"];
            /** Found After Release */
            found_after_release: components["schemas"]["FoundAfterRelease"][];
            /** Found After Release Approximate */
            found_after_release_approximate: number;
            /** Found After Release Total */
            found_after_release_total: number;
            /** Regressions */
            regressions: components["schemas"]["QualityRegression"][];
            /** Rounds */
            rounds: components["schemas"]["QualityRound"][];
        };
        /**
         * QualityRound
         * @description One closed round in the project and its quality.
         */
        QualityRound: {
            /** Blocked */
            blocked: number;
            /** Build */
            build: string | null;
            /** Days */
            days: number;
            /** Environment */
            environment: string | null;
            /** Failed */
            failed: number;
            /** Id */
            id: number;
            /** Not Checked */
            not_checked: number;
            /** Noted */
            noted: number;
            /** Number */
            number: number;
            /** Opened Tickets */
            opened_tickets: number;
            /** Pass Rate */
            pass_rate: number | null;
            /** Passed */
            passed: number;
            /** Regressions */
            regressions: number;
            /** Release */
            release: string | null;
        };
        /**
         * Ref
         * @description A link to a thing by its id, with the name it shows.
         */
        Ref: {
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /**
         * Refusal
         * @description A named rejection, in the one shape the server answers every one with (`app.main`, `domain_error`).
         *
         *     The text is in the request's language; the code and the params never change with it.
         */
        Refusal: {
            /**
             * Code
             * @enum {string}
             */
            code: "ACCOUNT_ALREADY_SUSPENDED" | "ACCOUNT_IS_ACTIVE" | "ACCOUNT_NOT_FOUND" | "ACCOUNT_SUSPENDED" | "ADMIN_CANNOT_NAME_SELF" | "ADMIN_CANNOT_SUSPEND_SELF" | "ADMIN_ONLY" | "AGENT_AT_WORK" | "AGENT_CANNOT_BE_OWNER" | "AGENT_CANNOT_CREATE_AGENT" | "AGENT_HAS_NO_STATE" | "AGENT_NAME_TAKEN" | "AGENT_NOT_ALLOWED" | "AGENT_NOT_FOUND" | "AGENT_NOT_STARTED" | "AGENT_NOT_YOURS" | "AGENT_ONLY" | "AGENT_RETIRED" | "AGENT_ROLE_ABOVE_OWNER" | "AGENT_TEXT_REQUIRED" | "AGENT_USES_MCP" | "ASSIGNEE_IS_AN_AGENT" | "ASSIGNEE_IS_THE_FIXER" | "ASSIGNEE_NOT_A_DEVELOPER" | "ASSIGNEE_NOT_A_TESTER" | "ATTACHMENT_EMPTY" | "ATTACHMENT_NOT_FOUND" | "ATTACHMENT_TOO_LARGE" | "ATTACHMENT_TYPE" | "CHANGE_REASON_NOTE_REQUIRED" | "CHANGE_REASON_REQUIRED" | "CHANGE_REASON_UNKNOWN" | "CHECK_BATCH_REFUSED" | "CHECK_FIELD_ONE_STEP" | "CHECK_INACTIVE" | "CHECK_LANGUAGES_EMPTY" | "CHECK_NOT_FOUND" | "CHECK_NOT_TAKEN" | "CHECK_PLACE_INACTIVE" | "CHECK_STEPS_REQUIRED" | "CHECK_TEXT_UNCHANGED" | "CHECK_TYPE_UNKNOWN" | "CLOSE_REASON_KIND" | "CLOSE_REASON_REQUIRED" | "CLOSE_REASON_UNKNOWN" | "DRAFT_NOT_FOUND" | "DRAFT_PLACE_OUT_OF_USE" | "DUPLICATE_OF_REQUIRED" | "DUPLICATE_OF_SELF" | "EMAIL_CONFIRMATION_INVALID" | "EMAIL_INVALID" | "EMAIL_OFF_LINK_INVALID" | "EMAIL_TAKEN" | "ENVIRONMENT_IN_USE" | "ENVIRONMENT_NAME_REQUIRED" | "ENVIRONMENT_NAME_TAKEN" | "ENVIRONMENT_NOT_FOUND" | "FIRST_RUN_DONE" | "FIXER_SETTING_NEEDS_TWO_PEOPLE" | "GIVE_BACK_REASON_REQUIRED" | "HELD_BY_ANOTHER" | "HOLDER_AT_WORK" | "INPUT_INVALID" | "INVITATION_EMAIL_LIMIT_REACHED" | "INVITATION_INVALID" | "INVITATION_LIMIT_REACHED" | "INVITATION_NOT_FOUND" | "INVITATION_PENDING" | "LAST_OWNER" | "MAIL_HOST_REQUIRED" | "MAIL_SERVER_NOT_SET" | "MEMBER_ALREADY_OWNER" | "MEMBER_EXISTS" | "MEMBER_NOT_FOUND" | "MENTION_IS_AN_AGENT" | "METHOD_NOT_ALLOWED" | "NODE_AFTER_NOT_SIBLING" | "NODE_NOT_FOUND" | "NODE_PARENT_NOT_FOUND" | "NODE_PREFIX_INVALID" | "NODE_PREFIX_ON_CHILD" | "NODE_PREFIX_REQUIRED" | "NODE_PREFIX_TAKEN" | "NODE_TITLE_TAKEN" | "NODE_TOO_DEEP" | "NOTIFY_EVERY_UNKNOWN" | "NOT_FOUND" | "NO_SUCH_ACCOUNT" | "ORIGIN_MISMATCH" | "OWNER_CHANGES_OWN_ROLES" | "OWNER_GRANT_INVALID" | "OWNER_GRANT_NOT_FOUND" | "OWNER_GRANT_PENDING" | "OWNER_ROLE_BY_GRANT" | "PART_NOT_IN_ROUND" | "PART_NOT_YOURS" | "PASSWORD_TOO_SHORT" | "PASSWORD_WRONG" | "PERMISSION_DENIED" | "PERMISSION_DENIED_RELATION" | "PERSON_NAME_REQUIRED" | "PREREQUISITE_NOT_FOUND" | "PRIORITY_UNKNOWN" | "PRODUCT_LANGUAGE_INACTIVE" | "PRODUCT_LANGUAGE_IN_USE" | "PRODUCT_LANGUAGE_NAME_REQUIRED" | "PRODUCT_LANGUAGE_NAME_TAKEN" | "PRODUCT_LANGUAGE_NOT_FOUND" | "PROJECT_EXISTS" | "PROJECT_HAS_ACTIVE_OWNER" | "PROJECT_NOT_FOUND" | "PROJECT_REPO_URL_INVALID" | "PROJECT_SLUG_INVALID" | "RELEASES_CARD_INVALID" | "RELEASE_NAME_REQUIRED" | "RELEASE_NAME_TAKEN" | "RELEASE_NOT_FOUND" | "RELEASE_NOT_READY" | "RELEASE_RELEASED" | "RELEASE_ROUND_RUNNING" | "REPEAT_KEY_REUSED" | "REQUEST_LIMIT_REACHED" | "REQUEST_TOO_LARGE" | "REQUEST_UNREADABLE" | "RESET_LINK_INVALID" | "RESULT_BETTER_THAN_STEP" | "RESULT_BLOCKED_BY_ONLY_WHEN_BLOCKED" | "RESULT_BLOCKED_REASON_REQUIRED" | "RESULT_BLOCKED_TICKET_CLOSED" | "RESULT_BLOCKED_WHOLE_CHECK" | "RESULT_FAIL_IS_BUG" | "RESULT_FAIL_NEEDS_FAILED_STEP" | "RESULT_NOTE_SEVERITY_NOT_ALLOWED" | "RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK" | "RESULT_PRODUCT_LANGUAGE_REQUIRED" | "RESULT_SEVERITY_NOT_ASKED" | "RESULT_SEVERITY_REQUIRED" | "RESULT_STEPS_INCOMPLETE" | "RESULT_STEP_JOINED_TAKES_ITS_TICKETS" | "RESULT_STEP_JOIN_INVALID" | "RESULT_STEP_OUT_OF_RANGE" | "RESULT_STEP_SEVERITY_REQUIRED" | "RESULT_STEP_TICKET_KIND_REQUIRED" | "RESULT_TICKET_KIND_REQUIRED" | "RESULT_UNCLEAR_NOTE_REQUIRED" | "RESULT_VALUE_UNKNOWN" | "RESULT_WORSE_NOTE_REQUIRED" | "RETURN_DATE_PAST" | "RETURN_POINT_TWO" | "RETURN_RELEASE_NOT_OPEN" | "ROLES_REQUIRED" | "ROLE_UNKNOWN" | "ROUND_CHECK_NOT_IN_ITS_LANGUAGES" | "ROUND_CHECK_OUT_OF_SCOPE" | "ROUND_CLOSED" | "ROUND_ENVIRONMENT_INACTIVE" | "ROUND_ENVIRONMENT_REQUIRED" | "ROUND_LANGUAGE_PRESENT" | "ROUND_NONE_RUNNING" | "ROUND_NOT_FOUND" | "ROUND_OVERLAPS" | "ROUND_SCOPE_EMPTY" | "SERVER_BUSY" | "SETUP_CODE_INVALID" | "SEVERITY_UNKNOWN" | "SIGN_IN_ADDRESS_PAUSED" | "SIGN_IN_FAILED" | "SIGN_IN_LOCKED" | "SIGN_IN_REQUIRED" | "SIGN_UP_CLOSED" | "SIGN_UP_LINK_INVALID" | "SIGN_UP_LINK_NOT_FOUND" | "STALL_DAYS_OUT_OF_RANGE" | "TICKET_ACTION_KIND" | "TICKET_ACTION_NOT_ALLOWED" | "TICKET_ACTION_UNKNOWN" | "TICKET_ALREADY_PAUSED" | "TICKET_ALREADY_STARTED" | "TICKET_ALREADY_YOURS" | "TICKET_ASSIGNEE_REQUIRED" | "TICKET_BODY_REQUIRED" | "TICKET_BUILD_REQUIRED" | "TICKET_COMMIT_REQUIRED" | "TICKET_FOUND_IN_RELEASE_BUG_ONLY" | "TICKET_NODE_WITH_CHECK" | "TICKET_NOT_FOUND" | "TICKET_NOT_PAUSED" | "TICKET_NOT_YOURS" | "TICKET_REACHED_REQUIRED" | "TICKET_SEVERITY_REQUIRED" | "TICKET_STEPS_TO_REPRODUCE_BUG_ONLY" | "TICKET_STEPS_TO_REPRODUCE_REQUIRED" | "TICKET_UNREAD_EVENTS" | "TIME_ZONE_UNKNOWN" | "TOKEN_INVALID" | "TOOL_ADDRESS_INVALID" | "VERDICT_BY_THE_FIXER" | "VERDICT_REASON_REQUIRED";
            /** Message */
            message: string;
            /** Params */
            params: {
                [key: string]: unknown;
            };
        };
        /**
         * ReleaseChoice
         * @description A release a deferral may name as its return point: an open one of the ticket's project.
         */
        ReleaseChoice: {
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /**
         * ReleaseEnvironmentRow
         * @description One environment on a release's page: its latest round in the release, or None when none checked it yet.
         */
        ReleaseEnvironmentRow: {
            /** Environment */
            environment: string | null;
            latest: components["schemas"]["RoundOut"] | null;
            /** Not Checked */
            not_checked: number | null;
            /** Rounds */
            rounds: number;
        };
        /**
         * ReleaseIn
         * @description A request to create a release or to correct an open one: its name and its target date, or none.
         */
        ReleaseIn: {
            /** Name */
            name: string;
            /** Target Date */
            target_date?: string | null;
        };
        /**
         * ReleaseOut
         * @description A release of the project, as the releases page lists it; `round_count` is how many rounds belong to it.
         *
         *     `verdict` is the verdict that counts: the latest, when no round of the release started after it. `created` is who
         *     made the release and when, and `released_by` who marked it released (the release's card says both).
         */
        ReleaseOut: {
            created: components["schemas"]["Stamp"];
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Released At */
            released_at: string | null;
            /** Released By */
            released_by: string | null;
            /** Round Count */
            round_count: number;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "released";
            /** Target Date */
            target_date: string | null;
            verdict: components["schemas"]["VerdictOut"] | null;
        };
        /**
         * ReleasePage
         * @description A release's page.
         *
         *     `verdict` counts; `dropped_verdict` is the latest one when a round started after it dropped it, and
         *     `dropped_by_round` is the number of the first round that did. `release_blockers` is what stops "released" now: a
         *     round still running, or a verdict that is not "ready".
         */
        ReleasePage: {
            /**
             * Carried Tickets
             * @default []
             */
            carried_tickets: components["schemas"]["CarriedTicket"][];
            /** Dropped By Round */
            dropped_by_round: number | null;
            dropped_verdict: components["schemas"]["VerdictOut"] | null;
            /** Environments */
            environments: components["schemas"]["ReleaseEnvironmentRow"][];
            /** Open Tickets */
            open_tickets: components["schemas"]["TicketBrief"][];
            release: components["schemas"]["ReleaseOut"];
            /** Release Blockers */
            release_blockers: ("round_running" | "not_ready")[];
            verdict: components["schemas"]["VerdictOut"] | null;
        };
        /**
         * Releases
         * @description What the releases page reads: the project's releases, open first, and the rounds the list shows open.
         *
         *     `rounds`, newest first, with their counts, actions and holders: the running ones, those of the open releases, and
         *     the round of the card chosen. `no_release` is the first page of "No release"; its "Show more" and a released release
         *     opened read the next ones (`GET /releases/rounds`), and a released release carries its `round_count` alone. `newest_round_number` is the number of the project's newest round, which the next one follows.
         *     `release_page` is the chosen release's page, when the card chosen is a release.
         */
        Releases: {
            /** Newest Round Number */
            newest_round_number: number | null;
            no_release: components["schemas"]["RoundsPage"];
            release_page: components["schemas"]["ReleasePage"] | null;
            /** Releases */
            releases: components["schemas"]["ReleaseOut"][];
            /**
             * Rounds
             * @default []
             */
            rounds: components["schemas"]["RoundOut"][];
        };
        /**
         * ReportChoices
         * @description What a report's filters offer.
         */
        ReportChoices: {
            /** Environments */
            environments: components["schemas"]["Ref"][];
            /** Releases */
            releases: components["schemas"]["Ref"][];
        };
        /**
         * ReportDays
         * @description How many of the last days a report reads; 90 by default. An enum, as `ReportRounds` is.
         * @enum {integer}
         */
        ReportDays: 30 | 90 | 180 | 365;
        /**
         * ReportRounds
         * @description How many of the newest closed rounds a report shows; 8 by default.
         *
         *     An enum, not `Literal[8, 16, 24]`: a query's value is text, and a literal of numbers refuses "8".
         * @enum {integer}
         */
        ReportRounds: 8 | 16 | 24;
        /**
         * ReportRow
         * @description A check in a round report: its latest result there, who recorded it, and its tickets.
         */
        ReportRow: {
            /** Block Lifted */
            block_lifted: boolean;
            /** Blocked By */
            blocked_by: string | null;
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Note */
            note: string | null;
            /** Product Language */
            product_language: string | null;
            /**
             * Result
             * @enum {string}
             */
            result: "pass" | "fail" | "note" | "na" | "unclear" | "blocked";
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            tested: components["schemas"]["Stamp"];
            /** Tickets */
            tickets: components["schemas"]["TicketBrief"][];
        };
        /**
         * ResetLinkOut
         * @description A reset link just given: its token, which no later answer carries, and when it stops working.
         */
        ResetLinkOut: {
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Token */
            token: string;
        };
        /**
         * ResetLinkPage
         * @description What a reset link shows before it is used: the email of the account whose password it sets.
         */
        ResetLinkPage: {
            /** Email */
            email: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /**
         * ResetRequestIn
         * @description A request for a reset link, from the "Forgot password" page: the email of the account.
         */
        ResetRequestIn: {
            /** Email */
            email: string;
        };
        /**
         * ResultIn
         * @description A request to save a check's result in the current round.
         */
        ResultIn: {
            /** Attachment Ids */
            attachment_ids?: number[];
            /** Blocked By */
            blocked_by?: string | null;
            /** Note */
            note?: string | null;
            /** Product Language Id */
            product_language_id?: number | null;
            /** Result */
            result: string;
            /** Severity */
            severity?: string | null;
            /** Steps */
            steps?: components["schemas"]["StepResultIn"][];
            /** Ticket Kind */
            ticket_kind?: ("bug" | "enhancement") | null;
        };
        /**
         * ResultLookupOut
         * @description A result value as a lookup, its code typed by the catalog's list, so the UI keys a table by it.
         *
         *     `takes_severity`: whether the result takes a severity.
         */
        ResultLookupOut: {
            /**
             * Code
             * @enum {string}
             */
            code: "pass" | "fail" | "note" | "na" | "unclear" | "blocked";
            /** Is Open */
            is_open: boolean | null;
            /** Kinds */
            kinds: ("bug" | "enhancement" | "feature")[] | null;
            /** Label Ar */
            label_ar: string;
            /** Label En */
            label_en: string;
            /** Prefix */
            prefix: string | null;
            /** Rank */
            rank: number | null;
            /** Takes Severity */
            takes_severity: boolean;
            /** Tone */
            tone: ("green" | "red" | "amber" | "blue" | "olive" | "grey") | null;
        };
        /**
         * ResultOut
         * @description A check's result in a round.
         */
        ResultOut: {
            /** Attachments */
            attachments: components["schemas"]["AttachmentOut"][];
            /** Blocked By */
            blocked_by: string | null;
            /** Check Version */
            check_version: number;
            /** Note */
            note: string | null;
            product_language: components["schemas"]["Ref"] | null;
            /**
             * Result
             * @enum {string}
             */
            result: "pass" | "fail" | "note" | "na" | "unclear" | "blocked";
            /** Round Id */
            round_id: number;
            /** Round Number */
            round_number: number;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Steps */
            steps: components["schemas"]["StepResultOut"][];
            tested: components["schemas"]["Stamp"];
        };
        /**
         * ResultSaved
         * @description The response to saving a result: the result, its effect, and the next check in the branch.
         */
        ResultSaved: {
            next_target: components["schemas"]["NextTarget"] | null;
            result: components["schemas"]["ResultOut"];
            /** Ticket Changes */
            ticket_changes: components["schemas"]["TicketChange"][];
        };
        /**
         * RolesIn
         * @description The roles a member is to hold: the whole set, not a change to it.
         */
        RolesIn: {
            /** Roles */
            roles: string[];
        };
        /**
         * RoundBrief
         * @description A round as a link shows it: its number, its title, its build and its environment.
         */
        RoundBrief: {
            /** Build */
            build: string | null;
            /** Environment */
            environment: string | null;
            /** Id */
            id: number;
            /** Number */
            number: number;
            /** Title */
            title: string;
        };
        /**
         * RoundCreate
         * @description A request to start rounds: one for each environment given, or one with none.
         */
        RoundCreate: {
            /** Build */
            build?: string | null;
            /** Environment Ids */
            environment_ids?: number[];
            /** Name */
            name?: string | null;
            /** Note */
            note?: string | null;
            /** Release Id */
            release_id?: number | null;
            scope?: components["schemas"]["RoundScopeIn"];
        };
        /**
         * RoundHistoryRow
         * @description A row in the check's history across rounds. result is empty if the check was not checked in that round.
         */
        RoundHistoryRow: {
            result: components["schemas"]["ResultOut"] | null;
            /** Round Id */
            round_id: number;
            /** Round Number */
            round_number: number;
            /** Round Status */
            round_status: string;
        };
        /**
         * RoundLanguageIn
         * @description A request to add a product language to a running round.
         */
        RoundLanguageIn: {
            /** Product Language Id */
            product_language_id: number;
        };
        /**
         * RoundLanguagePreview
         * @description A running round's counts now and with a product language added: the question before adding it.
         */
        RoundLanguagePreview: {
            after: components["schemas"]["Counts"];
            before: components["schemas"]["Counts"];
        };
        /**
         * RoundMenu
         * @description The bar's rounds' menu: every running round, and the last closed round of the release in view.
         *
         *     With no release in view, the last closed of the rounds with none; with no round in view, of the whole project.
         */
        RoundMenu: {
            last_closed: components["schemas"]["RoundMenuRow"] | null;
            /** Running */
            running: components["schemas"]["RoundMenuRow"][];
        };
        /**
         * RoundMenuRow
         * @description A round as the bar's rounds' menu lists it: its number, environment, build, release and how far it came.
         *
         *     New-ui 01.
         */
        RoundMenuRow: {
            /** Build */
            build: string | null;
            counts: components["schemas"]["Counts"];
            /** Environment */
            environment: string | null;
            /** Id */
            id: number;
            /** Number */
            number: number;
            release: components["schemas"]["Ref"] | null;
            /** Started By */
            started_by: string;
            /**
             * Status
             * @enum {string}
             */
            status: "running" | "closed";
            /** Title */
            title: string;
        };
        /**
         * RoundOut
         * @description A round with its counters.
         *
         *     `title` is what the round is called wherever it is listed: its name, or what it checks (`rounds.round_title`).
         *     `product_languages` are the round's languages, in the languages' order. `started_by` is the starter's
         *     display name. `allowed_actions` are the round's actions the person who asks may take now (`rounds.round_actions`); a
         *     read that draws no round button (the release page, the round report) sends none. `held` is who holds how many checks
         *     of a running round, the pool last; empty for a closed round and for a read that draws no holders.
         */
        RoundOut: {
            /**
             * Allowed Actions
             * @default []
             */
            allowed_actions: ("assign_part" | "add_round_language" | "set_round_release" | "update_round" | "close_round")[];
            /** Build */
            build: string | null;
            /** Closed At */
            closed_at: string | null;
            counts: components["schemas"]["Counts"];
            environment: components["schemas"]["Ref"] | null;
            /**
             * Held
             * @default []
             */
            held: components["schemas"]["SectionHolder"][];
            /** Id */
            id: number;
            /** Name */
            name: string | null;
            /** Note */
            note: string | null;
            /** Number */
            number: number;
            /**
             * Partial Codes
             * @default []
             */
            partial_codes: string[];
            /**
             * Product Languages
             * @default []
             */
            product_languages: components["schemas"]["Ref"][];
            release: components["schemas"]["Ref"] | null;
            /**
             * Scope
             * @enum {string}
             */
            scope: "tree" | "nodes" | "list";
            /**
             * Scope Check Codes
             * @default []
             */
            scope_check_codes: string[];
            /**
             * Scope Node Ids
             * @default []
             */
            scope_node_ids: number[];
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /** Started By */
            started_by: string;
            /** Status */
            status: string;
            /** Title */
            title: string;
        };
        /**
         * RoundPage
         * @description The round's page in one read.
         *
         *     It holds the round in view, its counts and pass rate, the open tickets by severity, the map, what needs attention,
         *     its recent activity, and the viewer's next check. With no round in view `round` is null, the counts empty, and the
         *     map's tiles carry no result and no holder.
         */
        RoundPage: {
            /** Activity */
            activity: components["schemas"]["ActivityRow"][];
            /** Attention */
            attention: components["schemas"]["AttentionRow"][];
            counts: components["schemas"]["Counts"];
            /** Mine */
            mine: number;
            /** Next Code */
            next_code: string | null;
            /** Next Node Id */
            next_node_id: number | null;
            open: components["schemas"]["TilePage"] | null;
            /** Open By Severity */
            open_by_severity: {
                [key: string]: number;
            };
            /** Pass Rate */
            pass_rate: number | null;
            /** Pool */
            pool: number;
            round: components["schemas"]["RoundOut"] | null;
            /** Sections */
            sections: components["schemas"]["MapSection"][];
            /** Started By Id */
            started_by_id: number | null;
        };
        /**
         * RoundReleaseIn
         * @description A request to correct a running round's release, or to take it out of any.
         */
        RoundReleaseIn: {
            /** Release Id */
            release_id: number | null;
        };
        /**
         * RoundReport
         * @description What a round found.
         */
        RoundReport: {
            /** Blocked */
            blocked: components["schemas"]["ReportRow"][];
            /** Failed */
            failed: components["schemas"]["ReportRow"][];
            /** Fixed */
            fixed: components["schemas"]["CompareRow"][];
            /** Languages Left */
            languages_left: {
                [key: string]: string[];
            };
            /** Opened Tickets */
            opened_tickets: components["schemas"]["TicketBrief"][];
            /** Partial */
            partial: components["schemas"]["PartialRow"][];
            previous: components["schemas"]["RoundBrief"] | null;
            /** Regressions */
            regressions: components["schemas"]["CompareRow"][];
            round: components["schemas"]["RoundOut"];
            /** Testers */
            testers: components["schemas"]["TesterCount"][];
        };
        /**
         * RoundScopeIn
         * @description What a round checks: the whole tree, sections and branches, or a hand-picked list of checks.
         */
        RoundScopeIn: {
            /** Check Codes */
            check_codes?: string[];
            /**
             * Kind
             * @default tree
             * @enum {string}
             */
            kind?: "tree" | "nodes" | "list";
            /** Node Ids */
            node_ids?: number[];
        };
        /**
         * RoundSections
         * @description The page "Round's sections": the round, its starter, who holds how much of it, and its sections and branches.
         */
        RoundSections: {
            /** Allowed Actions */
            allowed_actions: ("assign_part" | "add_round_language" | "set_round_release" | "update_round" | "close_round")[];
            /** Holders */
            holders: components["schemas"]["SectionHolder"][];
            round: components["schemas"]["RoundBrief"];
            /** Rows */
            rows: components["schemas"]["SectionRow"][];
            /** Started By */
            started_by: string;
            /** Started By Id */
            started_by_id: number;
        };
        /**
         * RoundUpdate
         * @description A request to correct a running round: its release (none for no release), its name and its build, each as the form holds it.
         *
         *     All three are sent: a field left out is no "keep it", so none is wiped by a request that forgot it.
         */
        RoundUpdate: {
            /** Build */
            build: string | null;
            /** Name */
            name: string | null;
            /** Release Id */
            release_id: number | null;
        };
        /**
         * RoundsPage
         * @description A page of rounds, newest first: the rounds, how many the list holds in all, and where the page began.
         *
         *     The releases page's "Show more" and a released release opened read it, and so does the agent's `rounds`, which
         *     carries the running rounds beside the page of closed ones.
         */
        RoundsPage: {
            /** Offset */
            offset: number;
            /** Rounds */
            rounds: components["schemas"]["RoundOut"][];
            /** Total */
            total: number;
        };
        /**
         * ScopeCounts
         * @description The open tickets of every kind in each of the tickets page's scopes: all, the person's own, and the pool.
         */
        ScopeCounts: {
            /** All */
            all: number;
            /** Mine */
            mine: number;
            /** Pool */
            pool: number;
        };
        /**
         * SearchHit
         * @description A check in the search results.
         */
        SearchHit: {
            /** Code */
            code: string;
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            /** Element */
            element: string;
            /** First Action */
            first_action: string;
        };
        /**
         * SearchHits
         * @description What the bar's search found: checks by code or text, and tickets by code or title.
         */
        SearchHits: {
            /** Checks */
            checks: components["schemas"]["SearchHit"][];
            /** Tickets */
            tickets: components["schemas"]["TicketBrief"][];
        };
        /**
         * SectionHolder
         * @description Who holds how many checks of a section or branch, or of the round.
         *
         *     A person (`person_id`, `name`), or the pool (both null).
         */
        SectionHolder: {
            /** Count */
            count: number;
            /** Name */
            name: string | null;
            /** Person Id */
            person_id: number | null;
        };
        /**
         * SectionRow
         * @description A section (depth 0) or branch (depth 1) of a running round: its checks, what is left, and who holds them.
         *
         *     `left` is how many wait for a result. `pool` is how many of them wait in the pool and `mine` in the asking person's
         *     queue; the take and give back forms read the checks themselves (`GET …/sections/{node_id}/checks`).
         */
        SectionRow: {
            /** Checks */
            checks: number;
            /** Depth */
            depth: number;
            /** Holders */
            holders: components["schemas"]["SectionHolder"][];
            /** Left */
            left: number;
            /** Mine */
            mine: number;
            node: components["schemas"]["Crumb"];
            /** Pool */
            pool: number;
        };
        /**
         * SecurityEventOut
         * @description One line of the security log: what happened, to whom, who did it, and from which address.
         *
         *     The event's two names are the catalog's, so the UI shows the one of its language, as for a lookup value.
         */
        SecurityEventOut: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Detail */
            detail: string | null;
            /** Done By */
            done_by: number | null;
            /** Done By Name */
            done_by_name: string | null;
            /**
             * Event Type
             * @enum {string}
             */
            event_type: "sign_in" | "sign_in_failed" | "sign_in_locked" | "sign_out" | "password_changed" | "email_changed" | "email_change_asked" | "email_change_cancelled" | "token_issued" | "token_revoked" | "token_refused" | "agent_retired" | "member_added" | "member_removed" | "roles_changed" | "owner_granted" | "owner_accepted" | "owner_declined" | "owner_grant_cancelled" | "invitation_no_account" | "invitation_emailed" | "account_suspended" | "account_reactivated" | "removed_from_all_projects" | "reset_link_asked" | "reset_link_given" | "owner_named" | "admin_recovered" | "member_left" | "owner_transferred" | "sign_up_link_made" | "sign_up_link_cancelled" | "sign_up_link_used" | "attachments_removed" | "mail_server_saved" | "email_turned_on" | "email_turned_off";
            /** Id */
            id: number;
            /** Ip */
            ip: string | null;
            /** Name Ar */
            name_ar: string;
            /** Name En */
            name_en: string;
            /** Project Slug */
            project_slug: string | null;
            /** Subject Id */
            subject_id: number | null;
            /** Subject Name */
            subject_name: string | null;
        };
        /**
         * SecurityLogOut
         * @description A page of the security log, newest first, and how many events the log holds under its filters (the pager's total).
         */
        SecurityLogOut: {
            /** Events */
            events: components["schemas"]["SecurityEventOut"][];
            /**
             * Projects
             * @default []
             */
            projects: components["schemas"]["ProjectName"][];
            /** Total */
            total: number;
        };
        /**
         * SeverityLookupOut
         * @description A severity as a lookup; `for_note`: whether a note takes it.
         */
        SeverityLookupOut: {
            /** Code */
            code: string;
            /** For Note */
            for_note: boolean;
            /** Is Open */
            is_open: boolean | null;
            /** Kinds */
            kinds: ("bug" | "enhancement" | "feature")[] | null;
            /** Label Ar */
            label_ar: string;
            /** Label En */
            label_en: string;
            /** Prefix */
            prefix: string | null;
            /** Rank */
            rank: number | null;
            /** Tone */
            tone: ("green" | "red" | "amber" | "blue" | "olive" | "grey") | null;
        };
        /**
         * SignIn
         * @description A request to sign in.
         */
        SignIn: {
            /** Email */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * SignUpIn
         * @description What a person gives to create an account while sign-up is open.
         */
        SignUpIn: {
            /** Email */
            email: string;
            /** Name */
            name: string;
            /** Password */
            password: string;
        };
        /**
         * SignUpLinkMade
         * @description A sign-up link just made: the link, and its token, shown in this answer alone (only its hash is kept).
         */
        SignUpLinkMade: {
            link: components["schemas"]["SignUpLinkOut"];
            /** Token */
            token: string;
        };
        /**
         * SignUpLinkOut
         * @description A sign-up link as the admin sees it: who made it and when, and "waiting", or "expired" once its 7 days passed.
         */
        SignUpLinkOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Created By Name */
            created_by_name: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Id */
            id: number;
            /**
             * State
             * @enum {string}
             */
            state: "waiting" | "expired";
        };
        /**
         * SignUpLinkPage
         * @description What a sign-up link shows before it is used: who made it, and when it stops working.
         */
        SignUpLinkPage: {
            /** Created By Name */
            created_by_name: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /**
         * StabilityCheck
         * @description A check whose results do not settle, under its gravest pattern.
         */
        StabilityCheck: {
            /** Code */
            code: string;
            /** Element */
            element: string;
            /**
             * Pattern
             * @enum {string}
             */
            pattern: "fix_did_not_hold" | "broke_after_stable" | "chronic_failure" | "swing" | "differs_by_environment" | "conflict_in_round" | "unclear_again";
            /** Strips */
            strips: components["schemas"]["StabilityStrip"][];
        };
        /**
         * StabilityReport
         * @description The checks' stability.
         */
        StabilityReport: {
            /** Checks */
            checks: components["schemas"]["StabilityCheck"][];
            choices: components["schemas"]["ReportChoices"];
            /** Closed Rounds */
            closed_rounds: number;
            /** Counts */
            counts: {
                [key: string]: number;
            };
            /** Enough */
            enough: boolean;
            /** Total */
            total: number;
            /** Untaken */
            untaken: components["schemas"]["UntakenCheck"][];
            /** Untaken Total */
            untaken_total: number;
            /** Upkeep */
            upkeep: components["schemas"]["UpkeepCheck"][];
        };
        /**
         * StabilityStrip
         * @description One environment's last 5 results of a check, oldest first; None for a round with no result.
         */
        StabilityStrip: {
            /** Cells */
            cells: (("pass" | "fail" | "note" | "na" | "unclear" | "blocked") | null)[];
            /** Environment */
            environment: string | null;
        };
        /**
         * Stamp
         * @description Who acted and when, for creation, editing and checking; `agent` marks an agent's act.
         */
        Stamp: {
            /**
             * Agent
             * @default false
             */
            agent: boolean;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** By */
            by: string;
        };
        /**
         * StateIn
         * @description A person's state in a project: away, or available.
         */
        StateIn: {
            /** Away */
            away: boolean;
        };
        /**
         * StepIn
         * @description A step in a request: what to do and what should happen.
         */
        StepIn: {
            /** Action */
            action: string;
            /** Expected */
            expected: string;
        };
        /**
         * StepOut
         * @description A step of a version.
         */
        StepOut: {
            /** Action */
            action: string;
            /** Expected */
            expected: string;
            /** Step No */
            step_no: number;
        };
        /**
         * StepResultIn
         * @description A step's result in a scenario, in a request.
         *
         *     A step that failed or got a note, and that no open ticket covers, opens a ticket of its own: it names that
         *     ticket's severity, and a step with a note its kind, unless it joins an earlier step's ticket (`with_step`), whose
         *     kind and severity it takes. "fail" always opens a bug.
         */
        StepResultIn: {
            /** Note */
            note?: string | null;
            /** Result */
            result: string;
            /** Severity */
            severity?: string | null;
            /** Step No */
            step_no: number;
            /** Ticket Kind */
            ticket_kind?: ("bug" | "enhancement") | null;
            /** With Step */
            with_step?: number | null;
        };
        /**
         * StepResultOut
         * @description A step's result.
         */
        StepResultOut: {
            /** Note */
            note: string | null;
            /**
             * Result
             * @enum {string}
             */
            result: "pass" | "fail" | "note" | "na" | "unclear" | "blocked";
            /** Step No */
            step_no: number;
        };
        /**
         * StuckRow
         * @description A thing of the person's stuck work on Home: which ticket, why it is stuck, and since when.
         *
         *     `since` is the stall's last act (or when the thing came, with no act), or the moment the return point came.
         */
        StuckRow: {
            /** Agent */
            agent: string | null;
            /** Code */
            code: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Pause Reason */
            pause_reason: string | null;
            /** Release */
            release: string | null;
            /** Return Date */
            return_date: string | null;
            /**
             * Since
             * Format: date-time
             */
            since: string;
            /** Slug */
            slug: string;
            /** Title */
            title: string;
            /**
             * Why
             * @enum {string}
             */
            why: "own" | "agent" | "release" | "date";
        };
        /**
         * SuspendIn
         * @description How the admin suspends an account: alone, or with its removal from all projects.
         */
        SuspendIn: {
            /**
             * Remove From Projects
             * @default false
             */
            remove_from_projects?: boolean;
        };
        /**
         * TaskBlocked
         * @description A row of the checks tab: the checks of one round and section blocked by a note, for the round's starter to decide on.
         *
         *     Record again, assign, or leave them to the close. `first_code` opens the first; `note` is its
         *     text.
         */
        TaskBlocked: {
            /** Count */
            count: number;
            /** First Code */
            first_code: string;
            how: components["schemas"]["TaskHow"] | null;
            /**
             * Lane
             * @enum {string}
             */
            lane: "answer" | "fix" | "verdict" | "check" | "assign";
            /** Note */
            note: string;
            round: components["schemas"]["RoundBrief"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            row: "blocked";
            section: components["schemas"]["Crumb"];
            /** Since */
            since: string | null;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /**
             * Waits On
             * @default 0
             */
            waits_on: number;
            /**
             * Why
             * @enum {string}
             */
            why: "queue" | "assign" | "owners";
        };
        /**
         * TaskDrafts
         * @description A waiting batch of the person's agent, at its place.
         */
        TaskDrafts: {
            /** Agent Name */
            agent_name: string;
            /** Batch Id */
            batch_id: number;
            /** Drafts */
            drafts: number;
            /** Node Id */
            node_id: number;
            /** Place */
            place: string;
            /**
             * Written At
             * Format: date-time
             */
            written_at: string;
        };
        /**
         * TaskHow
         * @description How a row of "My tasks" came to the person, a small line under its badge (docs/design-system.md § 9.1).
         *
         *     `person` is who assigned it (`assigned`) or its away holder (`away`); `round_number` the round a `pool` or
         *     `starter` row names. The UI holds the words.
         */
        TaskHow: {
            /**
             * Code
             * @enum {string}
             */
            code: "assigned" | "taken" | "pool" | "away" | "opened" | "back" | "wrote" | "starter" | "no_tester" | "blocked";
            /** Person */
            person: string | null;
            /** Round Number */
            round_number: number | null;
        };
        /**
         * TaskPartial
         * @description The first partial check of a section's row: what is left of it.
         */
        TaskPartial: {
            /** Code */
            code: string;
            /** Languages Left */
            languages_left: string[];
            /** Steps Recorded */
            steps_recorded: number;
            /** Steps Total */
            steps_total: number;
        };
        /**
         * TaskProject
         * @description A project of the person and what waits for them there, in the page's three tabs.
         *
         *     `away` is their own state in it, and `away_since` when it began, which the away chip's card says.
         */
        TaskProject: {
            /** Away */
            away: boolean;
            /** Away Since */
            away_since: string | null;
            /** Checks */
            checks: (components["schemas"]["TaskSection"] | components["schemas"]["TaskUnclear"] | components["schemas"]["TaskBlocked"])[];
            /**
             * Drafts
             * @default []
             */
            drafts: components["schemas"]["TaskDrafts"][];
            /** Name */
            name: string;
            /** Retests */
            retests: components["schemas"]["TaskRetest"][];
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /** Slug */
            slug: string;
            /** Tickets */
            tickets: components["schemas"]["TaskTicket"][];
        };
        /**
         * TaskRetest
         * @description A row of the retests tab, the person's retest queue: where to check it and the commit to check.
         *
         *     `environment` is the environment of the round it was found in, none for a ticket written directly; `check_code`
         *     and `step_no` the check and steps it was found on. `barred_from_judging` is who may neither hold nor judge the
         *     retest, whom an assign never names.
         */
        TaskRetest: {
            /** Barred From Judging */
            barred_from_judging: number | null;
            /** Check Code */
            check_code: string | null;
            /** Code */
            code: string;
            /** Commit Ref */
            commit_ref: string | null;
            /** Environment */
            environment: string | null;
            how: components["schemas"]["TaskHow"] | null;
            /**
             * Joined Steps
             * @default []
             */
            joined_steps: number[];
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /**
             * Lane
             * @enum {string}
             */
            lane: "answer" | "fix" | "verdict" | "check" | "assign";
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /**
             * Row
             * @default retest
             * @constant
             */
            row: "retest";
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Since */
            since: string | null;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /** Step No */
            step_no: number | null;
            /** Taken By */
            taken_by: string | null;
            /** Title */
            title: string;
            /**
             * Waits On
             * @default 0
             */
            waits_on: number;
            /**
             * Why
             * @enum {string}
             */
            why: "queue" | "assign" | "owners";
        };
        /**
         * TaskSection
         * @description A row of the checks tab: the person's checks of one round in one section, for one reason.
         *
         *     `left` of `total` wait for a result; `next_code` is the first that waits, in tree order; `continue_code` the first after
         *     the person's last result.
         */
        TaskSection: {
            /** Continue Code */
            continue_code: string | null;
            how: components["schemas"]["TaskHow"] | null;
            /**
             * Lane
             * @enum {string}
             */
            lane: "answer" | "fix" | "verdict" | "check" | "assign";
            /** Last Act At */
            last_act_at: string | null;
            /** Left */
            left: number;
            /** Next Code */
            next_code: string;
            partial: components["schemas"]["TaskPartial"] | null;
            round: components["schemas"]["RoundBrief"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            row: "section";
            section: components["schemas"]["Crumb"];
            /** Since */
            since: string | null;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /** Taken By */
            taken_by: string | null;
            /** Taken By Acted At */
            taken_by_acted_at: string | null;
            /** Total */
            total: number;
            /**
             * Waits On
             * @default 0
             */
            waits_on: number;
            /**
             * Why
             * @enum {string}
             */
            why: "queue" | "assign" | "owners";
        };
        /**
         * TaskTicket
         * @description A row of the tickets tab: a ticket whose fix or question is the person's.
         *
         *     `question` is the question waiting for them (a ticket that needs information); `given_back` and `given_back_by`
         *     are the reason and the name of the last give back, while the ticket waits in a pool.
         */
        TaskTicket: {
            /** Code */
            code: string;
            /** Given Back */
            given_back: string | null;
            /** Given Back By */
            given_back_by: string | null;
            how: components["schemas"]["TaskHow"] | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /**
             * Lane
             * @enum {string}
             */
            lane: "answer" | "fix" | "verdict" | "check" | "assign";
            /** Last Act At */
            last_act_at: string | null;
            /** Pause Reason */
            pause_reason: string | null;
            /** Paused At */
            paused_at: string | null;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Question */
            question: string | null;
            /**
             * Row
             * @default ticket
             * @constant
             */
            row: "ticket";
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Since */
            since: string | null;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Taken By */
            taken_by: string | null;
            /** Taken By Acted At */
            taken_by_acted_at: string | null;
            /** Title */
            title: string;
            /**
             * Waits On
             * @default 0
             */
            waits_on: number;
            /**
             * Why
             * @enum {string}
             */
            why: "queue" | "assign" | "owners";
        };
        /**
         * TaskUnclear
         * @description A row of the checks tab: an "unclear" check returned to the person, with its question.
         */
        TaskUnclear: {
            /** Code */
            code: string;
            how: components["schemas"]["TaskHow"] | null;
            /**
             * Lane
             * @enum {string}
             */
            lane: "answer" | "fix" | "verdict" | "check" | "assign";
            /** Question */
            question: string;
            round: components["schemas"]["RoundBrief"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            row: "unclear";
            /** Since */
            since: string | null;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /** Title */
            title: string;
            /**
             * Waits On
             * @default 0
             */
            waits_on: number;
            /**
             * Why
             * @enum {string}
             */
            why: "queue" | "assign" | "owners";
        };
        /**
         * TeamCard
         * @description One member's numbers in the period. The percents are None with nothing judged.
         */
        TeamCard: {
            /** Back Percent */
            back_percent: number | null;
            /** First Time Right Percent */
            first_time_right_percent: number | null;
            /** Fixes */
            fixes: number;
            /** Id */
            id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "human" | "agent";
            /** Name */
            name: string;
            /** Opened */
            opened: number;
            /** Owner */
            owner: string | null;
            /** Results */
            results: number;
            /** Retests */
            retests: number;
            /** Roles */
            roles: ("owner" | "tester" | "developer")[];
            /** Unclear Checks */
            unclear_checks: number;
        };
        /**
         * TeamReport
         * @description The team: each member, every agent after its owner.
         */
        TeamReport: {
            /** Cards */
            cards: components["schemas"]["TeamCard"][];
        };
        /**
         * TesterCount
         * @description A person who recorded results in a round, with how many of the round's latest results are theirs.
         *
         *     `agent` marks an agent, and `owner` names its owner, whose row the report lists right above it.
         */
        TesterCount: {
            /**
             * Agent
             * @default false
             */
            agent: boolean;
            /** Name */
            name: string;
            /** Owner */
            owner: string | null;
            /** Results */
            results: number;
        };
        /**
         * TicketAction
         * @description An action on a ticket: it moves the status or adds to the timeline.
         */
        TicketAction: {
            /**
             * Action
             * @enum {string}
             */
            action: "comment" | "request_info" | "assign" | "take" | "start_fix" | "ready_for_retest" | "pause" | "resume" | "give_back" | "close" | "reopen" | "defer" | "set_severity" | "set_priority" | "fixed" | "not_fixed" | "done" | "not_done";
            /** Assignee Id */
            assignee_id?: number | null;
            /** Attachment Ids */
            attachment_ids?: number[];
            /** Body */
            body?: string | null;
            /** Build */
            build?: string | null;
            /** Close Reason */
            close_reason?: string | null;
            /** Commit Ref */
            commit_ref?: string | null;
            /** Duplicate Of */
            duplicate_of?: string | null;
            /** Mention Ids */
            mention_ids?: number[];
            /** Priority */
            priority?: string | null;
            /** Reached */
            reached?: string | null;
            /** Resolution */
            resolution?: string | null;
            /** Return Date */
            return_date?: string | null;
            /** Return Release Id */
            return_release_id?: number | null;
            /** Severity */
            severity?: string | null;
        };
        /**
         * TicketBrief
         * @description A short ticket, shown on a check, in the origin chain, and in what came from it.
         */
        TicketBrief: {
            /** Close Reason */
            close_reason: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind") | null;
            /** Code */
            code: string;
            /**
             * Joined Steps
             * @default []
             */
            joined_steps: number[];
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Parent Code */
            parent_code: string | null;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Step No */
            step_no: number | null;
            /** Title */
            title: string;
        };
        /**
         * TicketChange
         * @description A saved result's effect on the tickets: opened, closed or reopened.
         */
        TicketChange: {
            /**
             * Change
             * @enum {string}
             */
            change: "opened" | "closed" | "reopened";
            /** Code */
            code: string;
        };
        /**
         * TicketCreate
         * @description A request to open a ticket by hand, from the owner or the developer.
         *
         *     The kind is required and never changes after, and the section is required unless the ticket comes from a check (then its
         *     section is the check's section). Every kind carries a severity, and the priority is born from it.
         */
        TicketCreate: {
            /** Attachment Ids */
            attachment_ids?: number[];
            /** Body */
            body?: string | null;
            /** Check Code */
            check_code?: string | null;
            /** Found In Release Id */
            found_in_release_id?: number | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Node Id */
            node_id?: number | null;
            /** Parent Code */
            parent_code?: string | null;
            /** Severity */
            severity?: string | null;
            /** Steps To Reproduce */
            steps_to_reproduce?: string | null;
            /** Title */
            title: string;
        };
        /**
         * TicketDetail
         * @description The ticket page in one call.
         *
         *     It carries the origin chain (ancestors from the top ancestor down to the direct parent), what came from the ticket of
         *     every kind, and the actions the person asking may take now, computed by the server and not the UI.
         */
        TicketDetail: {
            /** Agent At Work */
            agent_at_work: string | null;
            /** Allowed Actions */
            allowed_actions: ("comment" | "request_info" | "assign" | "take" | "start_fix" | "ready_for_retest" | "pause" | "resume" | "give_back" | "close" | "reopen" | "defer" | "set_severity" | "set_priority" | "fixed" | "not_fixed" | "done" | "not_done")[];
            /** Ancestors */
            ancestors: components["schemas"]["TicketBrief"][];
            /** Answer Assignee Id */
            answer_assignee_id: number | null;
            /** Assignee Id */
            assignee_id: number | null;
            ball: components["schemas"]["BallOut"];
            /** Barred From Judging */
            barred_from_judging: number | null;
            /** Check Code */
            check_code: string | null;
            /** Check Tickets */
            check_tickets: components["schemas"]["TicketOfCheck"][];
            /** Children */
            children: components["schemas"]["TicketBrief"][];
            /** Close Reason */
            close_reason: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind") | null;
            /**
             * Close Reasons Refused
             * @default []
             */
            close_reasons_refused: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind")[];
            /** Code */
            code: string;
            /** Commit Ref */
            commit_ref: string | null;
            created: components["schemas"]["Stamp"];
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            duplicate_of: components["schemas"]["TicketBrief"] | null;
            /** Duplicates */
            duplicates: components["schemas"]["TicketBrief"][];
            /** Events */
            events: components["schemas"]["TimelineEventOut"][];
            /** Following */
            following: boolean | null;
            /** Found In Release */
            found_in_release: string | null;
            held_by: components["schemas"]["HeldBy"] | null;
            /** Id */
            id: number;
            /**
             * Joined Steps
             * @default []
             */
            joined_steps: number[];
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /**
             * Lanes
             * @default []
             */
            lanes: components["schemas"]["Lane"][];
            /** Node Id */
            node_id: number | null;
            opened_round: components["schemas"]["RoundBrief"] | null;
            pause: components["schemas"]["PauseOut"] | null;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            product_language: components["schemas"]["Ref"] | null;
            /** Resolution */
            resolution: string | null;
            /** Retest Build */
            retest_build: string | null;
            /** Return Date */
            return_date: string | null;
            /** Return Release */
            return_release: string | null;
            /**
             * Return Releases
             * @default []
             */
            return_releases: components["schemas"]["ReleaseChoice"][];
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Step No */
            step_no: number | null;
            /** Steps To Reproduce */
            steps_to_reproduce: string | null;
            /** Taken By */
            taken_by: string | null;
            /** Taken By Acted At */
            taken_by_acted_at: string | null;
            /** Title */
            title: string;
        };
        /**
         * TicketList
         * @description One kind's tab: its rows, each status's counter in it, and the three tab counters, in one response.
         *
         *     It carries the three scopes' counters too.
         */
        TicketList: {
            /** Kind Counts */
            kind_counts: {
                [key: string]: components["schemas"]["KindCount"];
            };
            /** Open Count */
            open_count: number;
            /** Rows */
            rows: components["schemas"]["TicketRow"][];
            scope_counts: components["schemas"]["ScopeCounts"];
            /** Status Counts */
            status_counts: {
                [key: string]: number;
            };
            /** Total */
            total: number;
        };
        /**
         * TicketOfCheck
         * @description Another ticket of the same check, found in a round of the same environment and release, with that round.
         */
        TicketOfCheck: {
            /** Close Reason */
            close_reason: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind") | null;
            /** Code */
            code: string;
            /**
             * Joined Steps
             * @default []
             */
            joined_steps: number[];
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Parent Code */
            parent_code: string | null;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Round Number */
            round_number: number;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Step No */
            step_no: number | null;
            /** Title */
            title: string;
        };
        /**
         * TicketRow
         * @description A ticket in the tickets table. parent_kind marks a parent of another kind ("came from FEA-001").
         *
         *     `held_by` is who holds it now.
         */
        TicketRow: {
            /** Check Code */
            check_code: string | null;
            /** Close Reason */
            close_reason: ("fixed" | "done" | "by_design" | "cannot_reproduce" | "duplicate" | "wont_do" | "wrong_kind") | null;
            /** Code */
            code: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Created By */
            created_by: string;
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            /** Depth */
            depth: number;
            held_by: components["schemas"]["HeldBy"] | null;
            /** Id */
            id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Parent Code */
            parent_code: string | null;
            /** Parent Kind */
            parent_kind: ("bug" | "enhancement" | "feature") | null;
            /** Priority */
            priority: ("urgent" | "soon" | "later") | null;
            /** Reopen Count */
            reopen_count: number;
            /** Resolution */
            resolution: string | null;
            /** Severity */
            severity: ("blocker" | "major" | "minor") | null;
            /** Stale Days */
            stale_days: number | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Title */
            title: string;
        };
        /**
         * TileCardFacts
         * @description What a tile's hover card shows beside the tile, read when the card opens.
         *
         *     The check's type, who holds it in the round in view (`holder` is a name; none in the pool or with no round), who
         *     tested it and when, the counted result's note, and the tickets it opened, and the check's actions in the round in
         *     view the person may take now (`pools.check_actions`), which the map's menu offers.
         */
        TileCardFacts: {
            /**
             * Allowed Actions
             * @default []
             */
            allowed_actions: ("record_result" | "assign_part" | "take_part" | "give_back_part")[];
            /**
             * Check Type
             * @enum {string}
             */
            check_type: "display" | "required" | "input" | "boundary" | "calculation" | "behavior" | "effect" | "protection" | "permission" | "language" | "exploratory" | "scenario";
            /** Code */
            code: string;
            /** Holder */
            holder: string | null;
            /** Note */
            note: string | null;
            tested: components["schemas"]["Stamp"] | null;
            /** Tickets */
            tickets: components["schemas"]["TileTicket"][];
        };
        /**
         * TilePage
         * @description A window of a place's tiles in the round in view: the place's own checks in the scope, in tree order.
         *
         *     `total` is how many the scope holds there; `offset` the index of the first tile here. `before`, when the code asked
         *     for is a check of the place the scope leaves out: how many of the scope's checks stand before it, so its moves
         *     lead to the scope's checks around it.
         */
        TilePage: {
            /** Before */
            before: number | null;
            /** Node Id */
            node_id: number;
            /** Offset */
            offset: number;
            /** Tiles */
            tiles: components["schemas"]["MapTile"][];
            /** Total */
            total: number;
        };
        /**
         * TileTicket
         * @description A ticket a check opened, as the hover card lists it.
         */
        TileTicket: {
            /** Code */
            code: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bug" | "enhancement" | "feature";
            /** Parent Code */
            parent_code: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred";
            /** Title */
            title: string;
        };
        /**
         * TimelineEventOut
         * @description An event in the timeline.
         *
         *     `build` is the build a retest verdict was given on; none for every other event.
         */
        TimelineEventOut: {
            /** Attachments */
            attachments: components["schemas"]["AttachmentOut"][];
            /** Body */
            body: string | null;
            /** Build */
            build: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Done By Key */
            done_by_key: string;
            /**
             * Done By Kind
             * @enum {string}
             */
            done_by_kind: "human" | "agent";
            /** Done By Name */
            done_by_name: string;
            /**
             * Event Type
             * @enum {string}
             */
            event_type: "opened" | "comment" | "reply" | "request_info" | "assigned" | "taken" | "start_fix" | "ready_for_retest" | "paused" | "resumed" | "given_back" | "close" | "reopen" | "defer" | "severity_changed" | "priority_changed" | "fixed" | "not_fixed" | "done" | "not_done" | "child_opened";
            /** From Status */
            from_status: ("new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred") | null;
            /** Id */
            id: number;
            /** Round Number */
            round_number: number | null;
            /** To Status */
            to_status: ("new" | "needs_info" | "in_progress" | "awaiting_retest" | "closed" | "reopened" | "deferred") | null;
        };
        /**
         * ToolSettings
         * @description The tool's own settings, which the admin changes: open sign-up and email.
         */
        ToolSettings: {
            email: components["schemas"]["EmailSettings"];
            /** Open Sign Up */
            open_sign_up: boolean;
        };
        /**
         * TreeNode
         * @description A place of the project, with its whole subtree's counters in the current round.
         */
        TreeNode: {
            /** Child Count */
            child_count: number;
            /** Code Prefix */
            code_prefix: string | null;
            counts: components["schemas"]["Counts"];
            /** Depth */
            depth: number;
            /** Icon */
            icon: string | null;
            /** Id */
            id: number;
            /** Is Active */
            is_active: boolean;
            /** Parent Id */
            parent_id: number | null;
            /** Title */
            title: string;
        };
        /**
         * UnclearCheck
         * @description A check a person called "unclear" on its current text: the /qa-triage queue for rewriting.
         *
         *     rewritten_before means the current text is already a rewrite, by another person than the one who asks, so this
         *     is the second time and that person is asked instead of rewriting. `round_number` is the running round of the newest
         *     question; `ball` is whose turn it is: the owners, that round's starter and the writer of the current text.
         */
        UnclearCheck: {
            ball: components["schemas"]["BallOut"];
            /** Code */
            code: string;
            /** Crumbs */
            crumbs: components["schemas"]["Crumb"][];
            /** Element */
            element: string;
            /** Question */
            question: string;
            /** Rewritten Before */
            rewritten_before: boolean;
            /** Round Number */
            round_number: number;
            /** Version */
            version: number;
        };
        /**
         * UntakenCheck
         * @description An active check with no result in the last 120 days.
         */
        UntakenCheck: {
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Last Tested At */
            last_tested_at: string | null;
        };
        /**
         * UpkeepCheck
         * @description A check whose text changed: how many versions it has, and the reason given most often.
         */
        UpkeepCheck: {
            /** Code */
            code: string;
            /** Element */
            element: string;
            /** Reason */
            reason: ("unclear" | "wrong_steps" | "screen_changed" | "wording" | "wrong_type" | "other") | null;
            /** Versions */
            versions: number;
        };
        /**
         * VerdictIn
         * @description A request to give a release its readiness verdict: ready, or not ready with the reason.
         */
        VerdictIn: {
            /** Reason */
            reason?: string | null;
            /**
             * Verdict
             * @enum {string}
             */
            verdict: "ready" | "not_ready";
        };
        /**
         * VerdictOut
         * @description A readiness verdict: what the owner decided, why, and who gave it when.
         */
        VerdictOut: {
            given: components["schemas"]["Stamp"];
            /** Reason */
            reason: string | null;
            /**
             * Verdict
             * @enum {string}
             */
            verdict: "ready" | "not_ready";
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    admin_accounts_api_admin_accounts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminAccounts"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    memberships_of_api_admin_accounts__person_id__memberships_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccountMemberships"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    reactivate_account_api_admin_accounts__person_id__reactivate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    remove_from_all_projects_api_admin_accounts__person_id__remove_from_projects_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    give_reset_link_api_admin_accounts__person_id__reset_link_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResetLinkOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    suspend_account_api_admin_accounts__person_id__suspend_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SuspendIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    projects_overview_api_admin_projects_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOverview"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    name_owner_api_admin_projects__slug__owner_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NameOwnerIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnerGrantOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    owner_candidates_api_admin_projects__slug__owner_candidates_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnerCandidate"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    admin_security_log_api_admin_security_log_get: {
        parameters: {
            query?: {
                project?: string | null;
                offset?: number | null;
                limit?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityLogOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    tool_settings_api_admin_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ToolSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_tool_settings_api_admin_settings_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OpenSignUpIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ToolSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_email_on_api_admin_settings_email_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ToolSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    save_mail_server_api_admin_settings_mail_server_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MailServerIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ToolSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    send_test_message_api_admin_settings_test_message_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ToolSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    sign_up_links_api_admin_sign_up_links_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignUpLinkOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    make_sign_up_link_api_admin_sign_up_links_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignUpLinkMade"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    cancel_sign_up_link_api_admin_sign_up_links__link_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                link_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    confirm_email_api_email_confirmations__link__post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EmailConfirmed"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    turn_notifications_email_off_api_email_off__link__post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EmailOffOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    turn_notifications_email_on_api_email_off__link__on_post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EmailOffOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_first_run_api_first_run_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FirstRunOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_admin_api_first_run_admin_post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FirstRunIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    read_invitation_api_invitations__link__get: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    accept_invitation_link_api_invitations__link__accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Joined"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    accept_invitation_with_account_api_invitations__link__account_post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InvitationAccountIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    lookups_api_lookups_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lookups"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_me_api_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_agents_api_me_agents_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_agent_api_me_agents_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentName"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    rename_agent_api_me_agents__agent_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentName"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_agent_drafts_api_me_agents__agent_id__drafts_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentDrafts"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    retire_agent_api_me_agents__agent_id__retire_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_agent_token_api_me_agents__agent_id__token_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentTokenIssued"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    revoke_agent_token_api_me_agents__agent_id__token_revoke_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_browser_zone_api_me_browser_zone_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BrowserZoneIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    change_email_api_me_email_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    cancel_email_change_api_me_email_confirmation_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    home_api_me_home_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Home"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_invitations_api_me_invitations_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MyInvitation"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    accept_invitation_api_me_invitations__invitation_id__accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invitation_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Joined"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    decline_invitation_api_me_invitations__invitation_id__decline_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invitation_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    remember_last_project_api_me_last_project_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LastProjectIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_notifications_api_me_notifications_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Notifications"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    read_notifications_api_me_notifications_read_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NotificationsRead"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Notifications"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_notify_every_api_me_notify_every_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NotifyEveryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    accept_owner_grant_api_me_owner_grants__grant_id__accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                grant_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Joined"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    decline_owner_grant_api_me_owner_grants__grant_id__decline_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                grant_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    change_password_api_me_password_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_profile_api_me_profile_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProfileUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_projects_api_me_projects_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MyProjects"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_sign_ins_api_me_security_log_get: {
        parameters: {
            query?: {
                offset?: number | null;
                limit?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityLogOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    my_tasks_api_me_tasks_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MyTasks"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_project_api_p__slug__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_my_agent_api_p__slug__agents_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddAgentIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    remove_my_agent_api_p__slug__agents__agent_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                agent_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    upload_attachment_api_p__slug__attachments_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_attachment_api_p__slug__attachments_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AttachmentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_attachment_file_api_p__slug__attachments__attachment_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
                attachment_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_board_api_p__slug__board_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Board"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_bootstrap_api_p__slug__bootstrap_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Bootstrap"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_check_api_p__slug__checks_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_check_api_p__slug__checks__code__get: {
        parameters: {
            query?: {
                scope?: "all" | "mine" | "pool";
            };
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_check_api_p__slug__checks__code__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_check_history_api_p__slug__checks__code__history_get: {
        parameters: {
            query?: {
                offset?: number;
            };
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckHistory"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_check_active_api_p__slug__checks__code___state__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                state: "activate" | "deactivate";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_counts_api_p__slug__counts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FrameCounts"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    accept_drafts_api_p__slug__drafts_accept_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DraftIds"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftsAccepted"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    reject_drafts_api_p__slug__drafts_reject_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DraftIds"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    draft_review_api_p__slug__drafts__batch_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                batch_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftReview"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    edit_and_accept_draft_api_p__slug__drafts__draft_id__accept_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                draft_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftsAccepted"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_environment_api_p__slug__environments_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnvironmentIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnvironmentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    delete_environment_api_p__slug__environments__environment_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                environment_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    rename_environment_api_p__slug__environments__environment_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                environment_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnvironmentIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnvironmentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    move_environment_api_p__slug__environments__environment_id__move_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                environment_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnvironmentMove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnvironmentOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_environment_active_api_p__slug__environments__environment_id___state__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                environment_id: number;
                state: "activate" | "deactivate";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnvironmentOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_fixer_does_not_judge_api_p__slug__fixer_does_not_judge_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FixerDoesNotJudge"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FixerDoesNotJudgeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    pending_invitations_api_p__slug__invitations_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    invite_api_p__slug__invitations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    invite_by_link_api_p__slug__invitations_link_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteByLinkIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationLinkOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    cancel_invitation_api_p__slug__invitations__invitation_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invitation_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    leave_project_api_p__slug__leave_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_library_api_p__slug__library_get: {
        parameters: {
            query?: {
                place?: number | null;
                check?: string | null;
                pre?: boolean;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Library"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_members_api_p__slug__members_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Members"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    remove_member_api_p__slug__members__person_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_member_away_api_p__slug__members__person_id__away_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    grant_owner_api_p__slug__members__person_id__owner_grants_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OwnerGrantIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnerGrantOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    change_roles_api_p__slug__members__person_id__roles_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RolesIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_node_api_p__slug__nodes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NodeCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NodeDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_node_api_p__slug__nodes__node_id__get: {
        parameters: {
            query?: {
                at?: string | null;
                scope?: "all" | "mine" | "pool";
            };
            header?: never;
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NodeDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_node_api_p__slug__nodes__node_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NodeUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NodeDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_place_checks_api_p__slug__nodes__node_id__checks_get: {
        parameters: {
            query: {
                place: number;
                chip?: "all" | "pass" | "fail" | "note" | "unclear" | "blocked" | "untested" | "retest" | "changed" | "partial";
                scope?: "all" | "mine" | "pool";
                offset?: number;
                limit?: number;
                at?: string | null;
            };
            header?: never;
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlaceChecks"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_prerequisite_api_p__slug__nodes__node_id__prerequisites_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PrerequisiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PrerequisiteOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_place_closed_tickets_api_p__slug__nodes__node_id__tickets_closed_get: {
        parameters: {
            query: {
                kind: "bug" | "enhancement" | "feature";
                priority?: string | null;
                severity?: string | null;
                before_id?: number | null;
            };
            header?: never;
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlaceClosedTickets"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_tile_page_api_p__slug__nodes__node_id__tiles_get: {
        parameters: {
            query?: {
                scope?: "all" | "mine" | "pool" | "round";
                offset?: number;
                limit?: number;
                at?: string | null;
            };
            header?: never;
            path: {
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TilePage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_node_active_api_p__slug__nodes__node_id___state__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                node_id: number;
                state: "activate" | "deactivate";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NodeDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    cancel_owner_grant_api_p__slug__owner_grants__grant_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                grant_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_root_prerequisite_api_p__slug__prerequisites_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PrerequisiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PrerequisiteOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_prerequisite_api_p__slug__prerequisites__prerequisite_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                prerequisite_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PrerequisiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PrerequisiteOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_prerequisite_active_api_p__slug__prerequisites__prerequisite_id___state__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                prerequisite_id: number;
                state: "activate" | "deactivate";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_product_language_api_p__slug__product_languages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProductLanguageIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProductLanguageOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    delete_product_language_api_p__slug__product_languages__product_language_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_language_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    rename_product_language_api_p__slug__product_languages__product_language_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_language_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProductLanguageIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProductLanguageOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    move_product_language_api_p__slug__product_languages__product_language_id__move_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_language_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProductLanguageMove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProductLanguageOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_product_language_active_api_p__slug__product_languages__product_language_id___state__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_language_id: number;
                state: "activate" | "deactivate";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProductLanguageOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_releases_api_p__slug__releases_get: {
        parameters: {
            query?: {
                card?: string | null;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Releases"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_release_api_p__slug__releases_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleaseOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    release_names_api_p__slug__releases_names_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ref"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_release_rounds_api_p__slug__releases_rounds_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                offset?: number;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundsPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    release_page_api_p__slug__releases__release_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                release_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_release_api_p__slug__releases__release_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                release_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleaseOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    mark_released_api_p__slug__releases__release_id__release_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                release_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    give_verdict_api_p__slug__releases__release_id__verdict_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                release_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VerdictIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_flow_api_p__slug__reports_flow_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                environment_id?: number | null;
                days?: components["schemas"]["ReportDays"];
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FlowReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_hot_spots_api_p__slug__reports_hot_spots_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                environment_id?: number | null;
                days?: components["schemas"]["ReportDays"];
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HotSpotsReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_my_performance_api_p__slug__reports_my_performance_get: {
        parameters: {
            query?: {
                days?: components["schemas"]["ReportDays"];
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MyPerformance"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_quality_api_p__slug__reports_quality_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                environment_id?: number | null;
                rounds?: components["schemas"]["ReportRounds"];
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QualityReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_stability_api_p__slug__reports_stability_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                environment_id?: number | null;
                pattern?: ("fix_did_not_hold" | "broke_after_stable" | "chronic_failure" | "swing" | "differs_by_environment" | "conflict_in_round" | "unclear_again") | null;
                offset?: number | null;
                limit?: number | null;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StabilityReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_team_api_p__slug__reports_team_get: {
        parameters: {
            query?: {
                days?: components["schemas"]["ReportDays"];
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeamReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    report_file_api_p__slug__reports__report__file_get: {
        parameters: {
            query?: {
                release_id?: number | null;
                environment_id?: number | null;
                rounds?: components["schemas"]["ReportRounds"];
                days?: components["schemas"]["ReportDays"];
                pattern?: ("fix_did_not_hold" | "broke_after_stable" | "chronic_failure" | "swing" | "differs_by_environment" | "conflict_in_round" | "unclear_again") | null;
            };
            header?: never;
            path: {
                report: "quality" | "flow" | "stability" | "hot-spots" | "team" | "my-performance";
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": unknown;
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_round_page_api_p__slug__round_get: {
        parameters: {
            query?: {
                open_node?: number | null;
                at?: string | null;
                scope?: "all" | "mine" | "pool";
                with_window?: boolean;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_rounds_api_p__slug__rounds_get: {
        parameters: {
            query?: {
                offset?: number;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundsPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    start_rounds_api_p__slug__rounds_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoundCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    compare_rounds_api_p__slug__rounds_compare_get: {
        parameters: {
            query?: {
                a?: number | null;
                b?: number | null;
                all?: boolean;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CompareOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    leave_round_api_p__slug__rounds_leave_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    update_round_api_p__slug__rounds__round_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoundUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    close_round_api_p__slug__rounds__round_id__close_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    enter_round_api_p__slug__rounds__round_id__enter_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    assign_part_api_p__slug__rounds__round_id__parts_assign_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartAssign"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    give_back_part_api_p__slug__rounds__round_id__parts_give_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartGiveBack"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    take_part_api_p__slug__rounds__round_id__parts_take_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    tick_prerequisite_api_p__slug__rounds__round_id__prerequisites__prerequisite_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                prerequisite_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PrerequisiteTick"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    add_round_language_api_p__slug__rounds__round_id__product_languages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoundLanguageIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    preview_round_language_api_p__slug__rounds__round_id__product_languages__product_language_id__preview_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                product_language_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundLanguagePreview"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_round_release_api_p__slug__rounds__round_id__release_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoundReleaseIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    round_report_api_p__slug__rounds__round_id__report_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundReport"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    record_result_api_p__slug__rounds__round_id__results__code__put: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
                "accept-language"?: string | null;
            };
            path: {
                round_id: number;
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResultIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResultSaved"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    round_sections_api_p__slug__rounds__round_id__sections_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                round_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoundSections"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    section_checks_api_p__slug__rounds__round_id__sections__node_id__checks_get: {
        parameters: {
            query: {
                held: "pool" | "mine";
            };
            header?: never;
            path: {
                round_id: number;
                node_id: number;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckAt"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    search_api_p__slug__search_get: {
        parameters: {
            query?: {
                q?: string;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SearchHits"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_security_log_api_p__slug__security_log_get: {
        parameters: {
            query?: {
                offset?: number | null;
                limit?: number | null;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityLogOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_settings_api_p__slug__settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectSettings"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    set_my_state_api_p__slug__state_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_tickets_api_p__slug__tickets_get: {
        parameters: {
            query?: {
                kind?: "bug" | "enhancement" | "feature" | "all";
                status?: string;
                root_node_id?: number | null;
                priority?: string | null;
                severity?: string | null;
                opened_by?: string | null;
                scope?: "all" | "mine" | "pool";
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketList"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_ticket_api_p__slug__tickets_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TicketCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_closed_tickets_api_p__slug__tickets_closed_get: {
        parameters: {
            query?: {
                before_id?: number | null;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClosedTickets"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_ticket_api_p__slug__tickets__code__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    act_on_ticket_api_p__slug__tickets__code__actions_post: {
        parameters: {
            query?: never;
            header?: {
                "Repeat-Key"?: string | null;
                "accept-language"?: string | null;
            };
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TicketAction"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    follow_ticket_api_p__slug__tickets__code__follow_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    unfollow_ticket_api_p__slug__tickets__code__unfollow_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketDetail"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    get_tile_card_api_p__slug__tiles__code__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TileCardFacts"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    unclear_queue_api_p__slug__unclear_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UnclearCheck"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    list_projects_api_projects_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"][];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    create_project_api_projects_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    read_reset_link_api_reset_links__link__get: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResetLinkPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    use_reset_link_api_reset_links__link__post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewPasswordIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    ask_reset_link_api_reset_requests_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResetRequestIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    sign_in_api_sign_in_post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    sign_out_api_sign_out_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    sign_up_api_sign_up_post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignUpIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    read_sign_up_link_api_sign_up_links__link__get: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignUpLinkPage"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
    sign_up_by_link_api_sign_up_links__link__post: {
        parameters: {
            query?: never;
            header?: {
                "accept-language"?: string | null;
            };
            path: {
                link: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignUpIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description A named rejection */
            "4XX": {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Refusal"];
                };
            };
        };
    };
}
