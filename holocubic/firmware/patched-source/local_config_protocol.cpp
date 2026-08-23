#include "local_config_protocol.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <mbedtls/base64.h>
#include <ctype.h>
#include <sys/time.h>
#include <WiFi.h>

#include "app/app_conf.h"
#include "driver/rgb_led.h"
#include "sys/app_controller.h"

extern AppController *app_controller;

#define LOCAL_CONFIG_PROTOCOL_VERSION 1
#define LOCAL_CONFIG_MAX_LINE 640

static void send_json_response(const char *request_id, const char *module,
                               const char *action, bool ok,
                               const char *error = NULL)
{
    DynamicJsonDocument response(768);
    response["id"] = request_id ? request_id : "";
    response["module"] = module ? module : "";
    response["action"] = action ? action : "";
    response["ok"] = ok;
    if (error) response["error"] = error;
    Serial.print("DRCFG|");
    serializeJson(response, Serial);
    Serial.println();
}

static bool app_get_param(const char *app_name, const char *key, char *value, size_t value_size)
{
    if (!app_controller || !app_name || !key || !value || value_size == 0)
        return false;
    app_controller->send_to(SERVER_APP_NAME, app_name, APP_MESSAGE_READ_CFG, NULL, NULL);
    memset(value, 0, value_size);
    app_controller->send_to(SERVER_APP_NAME, app_name, APP_MESSAGE_GET_PARAM,
                            (void *)key, value);
    return value[0] && strcmp(value, "NULL");
}

static void app_read_config(const char *app_name)
{
    if (app_controller && app_name)
        app_controller->send_to(SERVER_APP_NAME, app_name, APP_MESSAGE_READ_CFG, NULL, NULL);
}

static bool app_set_param(const char *app_name, const char *key, const char *value)
{
    if (!app_controller || !app_name || !key || !value)
        return false;
    app_controller->send_to(SERVER_APP_NAME, app_name, APP_MESSAGE_SET_PARAM,
                            (void *)key, (void *)value);
    return true;
}

static void app_write_config(const char *app_name)
{
    if (app_controller && app_name)
        app_controller->send_to(SERVER_APP_NAME, app_name, APP_MESSAGE_WRITE_CFG, NULL, NULL);
}

static bool json_flag(JsonVariantConst value, uint8_t *output)
{
    if (!output || !value.is<int>()) return false;
    int number = value.as<int>();
    if (number < 0 || number > 1) return false;
    *output = number;
    return true;
}

static void send_aio_response(const char *request_id, const char *action,
                              bool ok, JsonDocument &data, const char *error = NULL)
{
    DynamicJsonDocument response(1536);
    response["id"] = request_id;
    response["module"] = "aio";
    response["action"] = action;
    response["ok"] = ok;
    if (ok) response["data"].set(data.as<JsonVariantConst>());
    else response["error"] = error ? error : "INVALID_AIO_SETTINGS";
    Serial.print("DRCFG|");
    serializeJson(response, Serial);
    Serial.println();
}

// Codex status uses a temporary, gentle breathing overlay. It never writes
// the user's RGB configuration; RESTORE returns immediately to that setting.
static bool set_codex_status_led(const char *state)
{
    if (!app_controller || !state) return false;
    if (!strcmp(state, "RESTORE"))
    {
        RgbConfig cfg;
        app_controller->read_config(&cfg);
        RgbParam restored = {cfg.mode,
                              cfg.min_value_0, cfg.min_value_1, cfg.min_value_2,
                              cfg.max_value_0, cfg.max_value_1, cfg.max_value_2,
                              cfg.step_0, cfg.step_1, cfg.step_2,
                              cfg.min_brightness, cfg.max_brightness,
                              cfg.brightness_step, cfg.time};
        return set_rgb_and_run(&restored);
    }

    uint8_t r = 32, g = 170, b = 255; // IDLE: calm cyan-blue
    if (!strcmp(state, "THINK") || !strcmp(state, "TOOL"))
    {
        r = 255; g = 176; b = 0;       // running: yellow
    }
    else if (!strcmp(state, "DONE"))
    {
        r = 0; g = 255; b = 88;        // finished: green
    }
    else if (!strcmp(state, "ERROR"))
    {
        r = 255; g = 20; b = 45;       // error: red
    }
    else if (strcmp(state, "IDLE"))
    {
        return false;
    }

    RgbParam breathing = {LED_MODE_RGB,
                           r, g, b, r, g, b,
                           0, 0, 0,
                           260, 760, 14, 35};
    return set_rgb_and_run(&breathing);
}

static void handle_generic_command(const String &line)
{
    DynamicJsonDocument request(1024);
    DeserializationError parse_error = deserializeJson(request, line.substring(6));
    if (parse_error)
    {
        send_json_response("", "system", "parse", false, "INVALID_JSON");
        return;
    }

    const char *request_id = request["id"] | "";
    const char *module = request["module"] | "";
    const char *action = request["action"] | "";

    if (!strcmp(module, "system") && !strcmp(action, "ping"))
    {
        DynamicJsonDocument response(512);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        response["data"]["protocol"] = LOCAL_CONFIG_PROTOCOL_VERSION;
        response["data"]["device"] = "HoloCubic_AIO";
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "capabilities"))
    {
        DynamicJsonDocument response(640);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        JsonArray capabilities = response["data"]["capabilities"].to<JsonArray>();
        capabilities.add("system.info@1");
#if APP_WEATHER_USE
        capabilities.add("weather.location@1");
#endif
#if APP_PICTURE_USE
        capabilities.add("picture.library@1");
        capabilities.add("picture.settings@1");
#endif
#if APP_STOCK_MARKET_USE
        capabilities.add("stock.settings@1");
#endif
        capabilities.add("aio.control@1");
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "launch_app"))
    {
        const char *name = request["params"]["name"] | "";
        bool ok = app_controller && name[0] && strlen(name) < APP_CONTROLLER_NAME_LEN &&
                  app_controller->app_launch(name) == 0;
        send_json_response(request_id, module, action, ok, ok ? NULL : "UNKNOWN_APP");
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "exit_app"))
    {
        if (app_controller) app_controller->app_exit();
        send_json_response(request_id, module, action, app_controller != NULL,
                           app_controller ? NULL : "NO_CONTROLLER");
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "wifi_info"))
    {
        DynamicJsonDocument response(320);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        bool connected = WiFi.status() == WL_CONNECTED;
        response["data"]["connected"] = connected;
        response["data"]["ip"] = connected ? WiFi.localIP().toString() : "";
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "wifi_settings"))
    {
        DynamicJsonDocument response(512);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = app_controller != NULL;
        if (!app_controller)
        {
            response["error"] = "NO_CONTROLLER";
        }
        else
        {
            app_controller->read_config(&app_controller->sys_cfg);
            JsonArray networks = response["data"]["networks"].to<JsonArray>();
            const String *ssids[] = {&app_controller->sys_cfg.ssid_0,
                                     &app_controller->sys_cfg.ssid_1,
                                     &app_controller->sys_cfg.ssid_2};
            const String *passwords[] = {&app_controller->sys_cfg.password_0,
                                         &app_controller->sys_cfg.password_1,
                                         &app_controller->sys_cfg.password_2};
            for (uint8_t slot = 0; slot < 3; ++slot)
            {
                JsonObject network = networks.createNestedObject();
                network["slot"] = slot;
                network["ssid"] = *ssids[slot];
                network["password_saved"] = passwords[slot]->length() > 0;
            }
        }
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "set_wifi_settings"))
    {
        int slot = request["params"]["slot"] | -1;
        const char *ssid = request["params"]["ssid"] | "";
        const char *password = request["params"]["password"] | "";
        bool valid = app_controller && slot >= 0 && slot < 3 && ssid[0] &&
                     strlen(ssid) <= 32 && strlen(password) <= 63;
        if (valid)
        {
            app_controller->read_config(&app_controller->sys_cfg);
            if (slot == 0) { app_controller->sys_cfg.ssid_0 = ssid; app_controller->sys_cfg.password_0 = password; }
            else if (slot == 1) { app_controller->sys_cfg.ssid_1 = ssid; app_controller->sys_cfg.password_1 = password; }
            else { app_controller->sys_cfg.ssid_2 = ssid; app_controller->sys_cfg.password_2 = password; }
            app_controller->write_config(&app_controller->sys_cfg);
        }
        send_json_response(request_id, module, action, valid,
                           valid ? NULL : "INVALID_WIFI_SETTINGS");
        return;
    }

    if (!strcmp(module, "system") && !strcmp(action, "codex_led"))
    {
        const char *state = request["params"]["state"] | "";
        bool ok = set_codex_status_led(state);
        send_json_response(request_id, module, action, ok,
                           ok ? NULL : "UNKNOWN_CODEX_LED_STATE");
        return;
    }

    // USB clock sync keeps the default clock accurate even when Wi-Fi is
    // unavailable. The PC bridge sends UTC epoch seconds; timezone rendering
    // remains owned by the Weather application's saved location settings.
    if (!strcmp(module, "system") && !strcmp(action, "set_time"))
    {
        // ESP32 Arduino 1.0 uses a 32-bit time_t; accept the supported
        // range through 2038 rather than enabling 64-bit ArduinoJson.
        unsigned long epoch_utc = request["params"]["epoch_utc"] | 0UL;
        bool ok = epoch_utc >= 1704067200UL && epoch_utc <= 2147483647UL;
        if (ok)
        {
            timeval value = {(time_t)epoch_utc, 0};
            settimeofday(&value, NULL);
        }
        send_json_response(request_id, module, action, ok,
                           ok ? NULL : "INVALID_EPOCH_UTC");
        return;
    }

#if APP_WEATHER_USE
    if (!strcmp(module, "weather") && !strcmp(action, "set_location"))
    {
        JsonObject params = request["params"];
        bool ok = weather_set_location(params["city"] | "",
                                       params["latitude"] | 999.0f,
                                       params["longitude"] | 999.0f,
                                       params["utc_offset_seconds"] | 999999,
                                       params["timezone"] | "");
        send_json_response(request_id, module, action, ok, ok ? NULL : "INVALID_VALUE");
        return;
    }

    if (!strcmp(module, "weather") && !strcmp(action, "get_location"))
    {
        char city[32] = {0};
        char timezone[56] = {0};
        float latitude = 0;
        float longitude = 0;
        int utc_offset = 0;
        bool configured = weather_get_location(city, sizeof(city), &latitude, &longitude,
                                               &utc_offset, timezone, sizeof(timezone));
        DynamicJsonDocument response(768);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        response["data"]["configured"] = configured;
        response["data"]["city"] = city;
        response["data"]["latitude"] = latitude;
        response["data"]["longitude"] = longitude;
        response["data"]["utc_offset_seconds"] = utc_offset;
        response["data"]["timezone"] = timezone;
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }
#endif

#if APP_PICTURE_USE
    if (!strcmp(module, "picture") && !strcmp(action, "get_settings"))
    {
        DynamicJsonDocument response(512);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        response["data"]["switch_interval_ms"] = picture_get_switch_interval();
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "set_settings"))
    {
        unsigned long interval = request["params"]["switch_interval_ms"] | 10000UL;
        bool ok = picture_set_switch_interval(interval);
        send_json_response(request_id, module, action, ok, ok ? NULL : "INVALID_VALUE");
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "list"))
    {
        char names[12][40] = {{0}};
        size_t count = picture_list_files(names, 12);
        DynamicJsonDocument response(1536);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = true;
        JsonArray files = response["data"]["files"].to<JsonArray>();
        for (size_t i = 0; i < count; ++i) files.add(names[i]);
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "upload_begin"))
    {
        const char *filename = request["params"]["filename"] | "";
        size_t size = request["params"]["size"] | 0;
        bool ok = picture_upload_begin(filename, size);
        send_json_response(request_id, module, action, ok,
                           ok ? NULL : "INVALID_NAME_SIZE_OR_EXISTS");
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "upload_chunk"))
    {
        const char *encoded = request["params"]["data"] | "";
        size_t offset = request["params"]["offset"] | 0;
        uint8_t decoded[256];
        size_t decoded_length = 0;
        int decode_result = mbedtls_base64_decode(decoded, sizeof(decoded), &decoded_length,
                                                   (const unsigned char *)encoded,
                                                   strlen(encoded));
        bool ok = decode_result == 0 && decoded_length > 0 &&
                  picture_upload_chunk(offset, decoded, decoded_length);
        send_json_response(request_id, module, action, ok, ok ? NULL : "INVALID_CHUNK");
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "upload_end"))
    {
        bool ok = picture_upload_end();
        send_json_response(request_id, module, action, ok, ok ? NULL : "INCOMPLETE_UPLOAD");
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "upload_abort"))
    {
        picture_upload_abort();
        send_json_response(request_id, module, action, true);
        return;
    }

    if (!strcmp(module, "picture") && !strcmp(action, "delete"))
    {
        const char *filename = request["params"]["filename"] | "";
        bool ok = picture_delete_file(filename);
        send_json_response(request_id, module, action, ok, ok ? NULL : "FILE_NOT_FOUND_OR_INVALID");
        return;
    }
#endif

#if APP_STOCK_MARKET_USE
    if (!strcmp(module, "stock") && !strcmp(action, "get_settings"))
    {
        char ids[164] = {0};
        unsigned long update_interval = 0;
        unsigned long switch_interval = 0;
        bool ok = stockmarket_get_settings(ids, sizeof(ids), &update_interval, &switch_interval);
        DynamicJsonDocument response(768);
        response["id"] = request_id;
        response["module"] = module;
        response["action"] = action;
        response["ok"] = ok;
        if (ok)
        {
            response["data"]["symbols"] = ids;
            response["data"]["update_interval_ms"] = update_interval;
            response["data"]["switch_interval_ms"] = switch_interval;
        }
        Serial.print("DRCFG|");
        serializeJson(response, Serial);
        Serial.println();
        return;
    }

    if (!strcmp(module, "stock") && !strcmp(action, "set_settings"))
    {
        const char *symbols = request["params"]["symbols"] | "";
        unsigned long update_interval = request["params"]["update_interval_ms"] | 0UL;
        unsigned long switch_interval = request["params"]["switch_interval_ms"] | 0UL;
        bool ok = stockmarket_set_settings(symbols, update_interval, switch_interval);
        send_json_response(request_id, module, action, ok, ok ? NULL : "INVALID_STOCK_SETTINGS");
        return;
    }
#endif

    if (!strcmp(module, "aio") && !strcmp(action, "catalog"))
    {
        DynamicJsonDocument data(1024);
        JsonArray sections = data["sections"].to<JsonArray>();
#if APP_ANNIVERSARY_USE
        sections.add("anniversary");
#endif
#if APP_BILIBILI_FANS_USE
        sections.add("bilibili");
#endif
#if APP_SCREEN_SHARE_USE
        sections.add("screen_share");
#endif
#if APP_MEDIA_PLAYER_USE
        sections.add("media");
#endif
#if APP_PC_RESOURCE_USE
        sections.add("pc_resource");
#endif
        sections.add("system");
        sections.add("rgb");
        data["file_manager"] = "Open File Manager on HoloCubic to start its FTP service.";
        send_aio_response(request_id, action, true, data);
        return;
    }

    if (!strcmp(module, "aio") && !strcmp(action, "get_settings"))
    {
        const char *section = request["params"]["section"] | "";
        DynamicJsonDocument data(1024);
        char value[64] = {0};
        bool ok = false;
#if APP_ANNIVERSARY_USE
        if (!strcmp(section, "anniversary"))
        {
            ok = app_get_param("Anniversary", "event_name0", value, sizeof(value));
            data["event_name0"] = value;
            ok = app_get_param("Anniversary", "target_date0", value, sizeof(value)) && ok;
            data["target_date0"] = value;
            ok = app_get_param("Anniversary", "event_name1", value, sizeof(value)) && ok;
            data["event_name1"] = value;
            ok = app_get_param("Anniversary", "target_date1", value, sizeof(value)) && ok;
            data["target_date1"] = value;
        }
        else
#endif
#if APP_BILIBILI_FANS_USE
        if (!strcmp(section, "bilibili"))
        {
            ok = app_get_param(BILI_APP_NAME, "bili_uid", value, sizeof(value));
            data["uid"] = value;
            ok = app_get_param(BILI_APP_NAME, "updataInterval", value, sizeof(value)) && ok;
            data["update_interval_ms"] = atol(value);
        }
        else
#endif
#if APP_SCREEN_SHARE_USE
        if (!strcmp(section, "screen_share"))
        {
            ok = app_get_param("Screen share", "powerFlag", value, sizeof(value));
            data["performance_mode"] = atoi(value);
        }
        else
#endif
#if APP_MEDIA_PLAYER_USE
        if (!strcmp(section, "media"))
        {
            ok = app_get_param("Media", "switchFlag", value, sizeof(value));
            data["auto_next"] = atoi(value);
            ok = app_get_param("Media", "powerFlag", value, sizeof(value)) && ok;
            data["performance_mode"] = atoi(value);
        }
        else
#endif
#if APP_PC_RESOURCE_USE
        if (!strcmp(section, "pc_resource"))
        {
            ok = app_get_param("PC Resource", "pc_ipaddr", value, sizeof(value));
            data["host"] = value;
            ok = app_get_param("PC Resource", "sensorUpdataInterval", value, sizeof(value)) && ok;
            data["update_interval_ms"] = atol(value);
        }
        else
#endif
        if (!strcmp(section, "system"))
        {
            ok = app_controller != NULL;
            if (ok)
            {
                data["power_mode"] = app_controller->sys_cfg.power_mode;
                data["backlight"] = app_controller->sys_cfg.backLight;
                data["rotation"] = app_controller->sys_cfg.rotation;
                data["auto_calibration_mpu"] = app_controller->sys_cfg.auto_calibration_mpu;
                data["mpu_order"] = app_controller->sys_cfg.mpu_order;
                data["auto_start_app"] = app_controller->sys_cfg.auto_start_app;
            }
        }
        else if (!strcmp(section, "rgb"))
        {
            ok = app_controller != NULL;
            if (ok)
            {
                RgbConfig &cfg = app_controller->rgb_cfg;
                data["mode"] = cfg.mode;
                data["min0"] = cfg.min_value_0; data["min1"] = cfg.min_value_1; data["min2"] = cfg.min_value_2;
                data["max0"] = cfg.max_value_0; data["max1"] = cfg.max_value_1; data["max2"] = cfg.max_value_2;
                data["step0"] = cfg.step_0; data["step1"] = cfg.step_1; data["step2"] = cfg.step_2;
                data["min_brightness"] = cfg.min_brightness; data["max_brightness"] = cfg.max_brightness;
                data["brightness_step"] = cfg.brightness_step; data["time_ms"] = cfg.time;
            }
        }
        send_aio_response(request_id, action, ok, data, "UNSUPPORTED_AIO_SECTION");
        return;
    }

    if (!strcmp(module, "aio") && !strcmp(action, "set_settings"))
    {
        const char *section = request["params"]["section"] | "";
        JsonObject params = request["params"];
        bool ok = false;
        char number[20] = {0};
#if APP_ANNIVERSARY_USE
        if (!strcmp(section, "anniversary"))
        {
            const char *name0 = params["event_name0"] | "";
            const char *date0 = params["target_date0"] | "";
            const char *name1 = params["event_name1"] | "";
            const char *date1 = params["target_date1"] | "";
            int y, m, d;
            bool dates_ok = strlen(name0) && strlen(name1) && strlen(name0) < 30 && strlen(name1) < 30 &&
                            strchr(name0, '\n') == NULL && strchr(name1, '\n') == NULL &&
                            sscanf(date0, "%d.%d.%d", &y, &m, &d) == 3 && m >= 1 && m <= 12 && d >= 1 && d <= 31 &&
                            sscanf(date1, "%d.%d.%d", &y, &m, &d) == 3 && m >= 1 && m <= 12 && d >= 1 && d <= 31;
            if (dates_ok)
            {
                app_read_config("Anniversary");
                app_set_param("Anniversary", "event_name0", name0); app_set_param("Anniversary", "target_date0", date0);
                app_set_param("Anniversary", "event_name1", name1); app_set_param("Anniversary", "target_date1", date1);
                app_write_config("Anniversary"); ok = true;
            }
        }
        else
#endif
#if APP_BILIBILI_FANS_USE
        if (!strcmp(section, "bilibili"))
        {
            const char *uid = params["uid"] | "";
            unsigned long interval = params["update_interval_ms"] | 0UL;
            bool digits = strlen(uid) > 0 && strlen(uid) < 20;
            for (const char *p = uid; *p; ++p) if (!isdigit((unsigned char)*p)) digits = false;
            if (digits && interval >= 60000UL && interval <= 86400000UL)
            {
                snprintf(number, sizeof(number), "%lu", interval);
                app_read_config(BILI_APP_NAME);
                app_set_param(BILI_APP_NAME, "bili_uid", uid); app_set_param(BILI_APP_NAME, "updataInterval", number);
                app_write_config(BILI_APP_NAME); ok = true;
            }
        }
        else
#endif
#if APP_SCREEN_SHARE_USE
        if (!strcmp(section, "screen_share"))
        {
            uint8_t flag;
            if (json_flag(params["performance_mode"], &flag))
            {
                snprintf(number, sizeof(number), "%u", flag);
                app_read_config("Screen share");
                app_set_param("Screen share", "powerFlag", number); app_write_config("Screen share"); ok = true;
            }
        }
        else
#endif
#if APP_MEDIA_PLAYER_USE
        if (!strcmp(section, "media"))
        {
            uint8_t auto_next, performance;
            if (json_flag(params["auto_next"], &auto_next) && json_flag(params["performance_mode"], &performance))
            {
                app_read_config("Media");
                snprintf(number, sizeof(number), "%u", auto_next); app_set_param("Media", "switchFlag", number);
                snprintf(number, sizeof(number), "%u", performance); app_set_param("Media", "powerFlag", number);
                app_write_config("Media"); ok = true;
            }
        }
        else
#endif
#if APP_PC_RESOURCE_USE
        if (!strcmp(section, "pc_resource"))
        {
            const char *host = params["host"] | "";
            unsigned long interval = params["update_interval_ms"] | 0UL;
            bool host_ok = strlen(host) > 0 && strlen(host) < 32;
            for (const char *p = host; *p; ++p) if (!(isdigit((unsigned char)*p) || *p == '.')) host_ok = false;
            if (host_ok && interval >= 500UL && interval <= 60000UL)
            {
                snprintf(number, sizeof(number), "%lu", interval);
                app_read_config("PC Resource");
                app_set_param("PC Resource", "pc_ipaddr", host); app_set_param("PC Resource", "sensorUpdataInterval", number);
                app_write_config("PC Resource"); ok = true;
            }
        }
        else
#endif
        if (!strcmp(section, "system") && app_controller)
        {
            uint8_t power = params["power_mode"] | 2;
            uint8_t backlight = params["backlight"] | 0;
            uint8_t rotation = params["rotation"] | 8;
            uint8_t calibrate = params["auto_calibration_mpu"] | 2;
            uint8_t order = params["mpu_order"] | 8;
            const char *auto_start = params["auto_start_app"] | "";
            bool name_ok = strlen(auto_start) > 0 && strlen(auto_start) < 24;
            for (const char *p = auto_start; *p; ++p) if (!(isalnum((unsigned char)*p) || *p == ' ' || *p == '_' || *p == '-')) name_ok = false;
            if (power <= 1 && backlight >= 1 && backlight <= 100 && rotation <= 7 && calibrate <= 1 && order <= 7 && name_ok)
            {
                app_controller->sys_cfg.power_mode = power; app_controller->sys_cfg.backLight = backlight;
                app_controller->sys_cfg.rotation = rotation; app_controller->sys_cfg.auto_calibration_mpu = calibrate;
                app_controller->sys_cfg.mpu_order = order; app_controller->sys_cfg.auto_start_app = auto_start;
                app_controller->write_config(&app_controller->sys_cfg); ok = true;
            }
        }
        else if (!strcmp(section, "rgb") && app_controller)
        {
            RgbConfig &cfg = app_controller->rgb_cfg;
            JsonArray values = params["values"].as<JsonArray>();
            bool compact = !values.isNull() && values.size() == 14;
            int mode = compact ? values[0].as<int>() : (params["mode"] | -1);
            int min0 = compact ? values[1].as<int>() : (params["min0"] | -1);
            int min1 = compact ? values[2].as<int>() : (params["min1"] | -1);
            int min2 = compact ? values[3].as<int>() : (params["min2"] | -1);
            int max0 = compact ? values[4].as<int>() : (params["max0"] | -1);
            int max1 = compact ? values[5].as<int>() : (params["max1"] | -1);
            int max2 = compact ? values[6].as<int>() : (params["max2"] | -1);
            int step0 = compact ? values[7].as<int>() : (params["step0"] | 0);
            int step1 = compact ? values[8].as<int>() : (params["step1"] | 0);
            int step2 = compact ? values[9].as<int>() : (params["step2"] | 0);
            int min_brightness = compact ? values[10].as<int>() : (params["min_brightness"] | -1);
            int max_brightness = compact ? values[11].as<int>() : (params["max_brightness"] | -1);
            int brightness_step = compact ? values[12].as<int>() : (params["brightness_step"] | -1);
            int time_ms = compact ? values[13].as<int>() : (params["time_ms"] | -1);
            if (mode >= 0 && mode <= 1 && min0 >= 0 && min1 >= 0 && min2 >= 0 && max0 >= min0 && max1 >= min1 && max2 >= min2 &&
                max0 <= 255 && max1 <= 255 && max2 <= 255 && step0 >= -100 && step0 <= 100 && step1 >= -100 && step1 <= 100 && step2 >= -100 && step2 <= 100 &&
                min_brightness >= 0 && max_brightness >= min_brightness && max_brightness <= 1000 && brightness_step >= 0 && brightness_step <= 100 && time_ms >= 10 && time_ms <= 1000)
            {
                cfg.mode = mode; cfg.min_value_0 = min0; cfg.min_value_1 = min1; cfg.min_value_2 = min2;
                cfg.max_value_0 = max0; cfg.max_value_1 = max1; cfg.max_value_2 = max2;
                cfg.step_0 = step0; cfg.step_1 = step1; cfg.step_2 = step2;
                cfg.min_brightness = min_brightness; cfg.max_brightness = max_brightness;
                cfg.brightness_step = brightness_step; cfg.time = time_ms;
                // Rebuilding the legacy RGB FreeRTOS task can take longer than a serial
                // request window. Acknowledge the validated configuration first; the next
                // command is processed only after persistence and runtime apply finish.
                DynamicJsonDocument data(96);
                data["section"] = section;
                send_aio_response(request_id, action, true, data);
                app_controller->write_config(&cfg);
                return;
            }
        }
        DynamicJsonDocument data(96);
        data["section"] = section;
        send_aio_response(request_id, action, ok, data);
        return;
    }

    send_json_response(request_id, module, action, false, "UNSUPPORTED_COMMAND");
}

static void handle_legacy_geo(const String &line)
{
#if APP_WEATHER_USE
    String fields[5];
    int start = 6;
    for (int i = 0; i < 5; ++i)
    {
        int separator = line.indexOf('|', start);
        if (i < 4 && separator < 0)
        {
            Serial.println("DRGEO_ERROR|FORMAT");
            return;
        }
        fields[i] = separator < 0 ? line.substring(start) : line.substring(start, separator);
        start = separator + 1;
        fields[i].trim();
    }
    bool ok = weather_set_location(fields[0].c_str(), fields[1].toFloat(), fields[2].toFloat(),
                                   fields[3].toInt(), fields[4].c_str());
    Serial.println(ok ? "DRGEO_OK|1" : "DRGEO_ERROR|VALUE");
#else
    Serial.println("DRGEO_ERROR|UNSUPPORTED");
#endif
}

void local_config_serial_process(void)
{
    static String input;
    while (Serial.available())
    {
        char ch = (char)Serial.read();
        if (ch == '\r') continue;
        if (ch == '\n')
        {
            if (input.startsWith("DRCFG|")) handle_generic_command(input);
            else if (input.startsWith("DRGEO|")) handle_legacy_geo(input);
            else if (input == "DRGEO_PING") Serial.println("DRGEO_PONG|1");
            input = "";
        }
        else if (input.length() < LOCAL_CONFIG_MAX_LINE)
        {
            input += ch;
        }
        else
        {
            input = "";
            Serial.println("DRCFG|{\"ok\":false,\"error\":\"TOO_LONG\"}");
        }
    }
}
