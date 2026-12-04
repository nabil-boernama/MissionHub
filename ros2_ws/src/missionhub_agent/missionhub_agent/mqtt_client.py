import json
import logging
import threading

import paho.mqtt.client as mqtt

from missionhub_agent.mqtt_config import MQTTConfig


logger = logging.getLogger(__name__)


class MissionHubMQTTClient:
    def __init__(
        self,
        config: MQTTConfig,
        client_id: str,
        on_message=None,
        subscriptions=None,
    ):
        self.config = config
        self.client_id = client_id
        self.message_handler = on_message
        self.subscriptions = list(subscriptions or [])

        self.connected = threading.Event()
        self.ready = threading.Event()

        self.pending_subscriptions = set()
        self.subscription_failed = False

        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.on_subscribe = self._on_subscribe

        self.client.reconnect_delay_set(
            min_delay=1,
            max_delay=30,
        )

        self.client.max_queued_messages_set(100)

        if config.username is not None:
            self.client.username_pw_set(
                config.username,
                config.password,
            )

        if config.tls:
            self.client.tls_set(
                ca_certs=config.ca_file,
            )

            self.client.tls_insecure_set(False)

    def _on_connect(
        self, client, userdata, flags,
        reason_code, properties,
    ):
        self.ready.clear()
        self.connected.clear()
        self.pending_subscriptions.clear()
        self.subscription_failed = False

        if reason_code.is_failure:
            logger.error(
                "MQTT connection rejected: %s",
                reason_code,
            )
            return

        self.connected.set()

        logger.info(
            "MQTT connected: %s",
            self.client_id,
        )

        for topic, qos in self.subscriptions:
            rc, mid = client.subscribe(topic, qos)

            if rc != mqtt.MQTT_ERR_SUCCESS:
                self.subscription_failed = True
                logger.error(
                    "Unable to subscribe: %s",
                    topic,
                )
            else:
                self.pending_subscriptions.add(mid)

        if (
            not self.pending_subscriptions
            and not self.subscription_failed
        ):
            self.ready.set()

    def _on_subscribe(
        self, client, userdata, mid,
        reason_codes, properties,
    ):
        if any(code.is_failure for code in reason_codes):
            self.subscription_failed = True
            logger.error("MQTT subscription rejected")

        self.pending_subscriptions.discard(mid)

        if (
            not self.pending_subscriptions
            and not self.subscription_failed
        ):
            self.ready.set()

    def _on_disconnect(
        self, client, userdata, flags,
        reason_code, properties,
    ):
        self.connected.clear()
        self.ready.clear()

        logger.info(
            "MQTT disconnected: %s",
            reason_code,
        )

    def _on_message(
        self, client, userdata, message,
    ):
        try:
            payload = json.loads(
                message.payload.decode("utf-8")
            )

            if self.message_handler is not None:
                self.message_handler(
                    message.topic,
                    payload,
                )

        except Exception:
            logger.exception(
                "Unable to process MQTT message"
            )

    def start(self, timeout=15):
        self.client.connect_async(
            host=self.config.host,
            port=self.config.port,
            keepalive=self.config.keepalive,
        )

        self.client.loop_start()

        if not self.ready.wait(timeout):
            self.stop()

            raise TimeoutError(
                f"MQTT client not ready: {self.client_id}"
            )

    def publish(
        self,
        topic,
        payload,
        qos=0,
        retain=False,
    ):
        if not self.ready.is_set():
            raise ConnectionError(
                "MQTT client is not ready"
            )

        info = self.client.publish(
            topic=topic,
            payload=json.dumps(
                payload,
                allow_nan=False,
            ),
            qos=qos,
            retain=retain,
        )

        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(
                f"MQTT publish failed: {info.rc}"
            )

        return info

    def stop(self):
        self.ready.clear()
        self.connected.clear()

        self.client.disconnect()
        self.client.loop_stop()

    @property
    def is_connected(self):
        return self.connected.is_set()

    @property
    def is_ready(self):
        return self.ready.is_set()