(* FB_PRICEIN: the spot price from the price bridge over MQTT (the controller never fetches from the internet: a
   bridge on the IT side publishes, the controller subscribes). Topic spot/<AREA>/flat60: one flat JSON object,
   valid, beat, hour, tomorrow_ok, known, p0 = the running hour, p1.. the upcoming ones (up to 48). The message
   is read over several calls, 6 numbers per call, from a copy, and taken over in one step when complete
   (pattern and blocks from the skill's spot-price and mqtt-subscribe examples). *)

MQ(ENABLE := Enable, BROKER_IP := BrokerIP, BROKER_PORT := BrokerPort, CLIENT_ID := ClientId, USER := '',
   PASSWORD := '', TOPIC := Topic, TS := TS);
Connected := MQ.CONNECTED;
MqState := MQ.STATE;
Msgs := MQ.MSG_CNT;

IF MQ.NEW_MSG AND NOT PARSING THEN
    BUF := MQ.PAYLOAD;
    BLEN := MQ.PAYLOAD_LEN;
    PARSING := TRUE;
    PK := 0;
    TKNOWN := 0;
END_IF;
IF PARSING THEN
    FOR PKN := 1 TO 6 DO
        IF PARSING THEN
            IF PK <= 4 THEN
                CASE PK OF
                    0: KEY := 'valid';
                    1: KEY := 'beat';
                    2: KEY := 'hour';
                    3: KEY := 'tomorrow_ok';
                    4: KEY := 'known';
                END_CASE;
                JN(BUF := BUF, BUF_LEN := BLEN, KEY := KEY);
                HF[PK] := JN.FOUND;
                HV[PK] := JN.VALUE;
                IF PK = 4 AND JN.FOUND THEN
                    TKNOWN := LIMIT(0, TO_INT(JN.VALUE), 48);
                END_IF;
                PK := PK + 1;
            ELSIF PK - 5 < TKNOWN THEN
                I := PK - 5;
                IF I < 10 THEN
                    KEY := CONCAT('p', MID(DIG, 1, I + 1));
                ELSE
                    KEY := CONCAT(CONCAT('p', MID(DIG, 1, I / 10 + 1)), MID(DIG, 1, I MOD 10 + 1));
                END_IF;
                JN(BUF := BUF, BUF_LEN := BLEN, KEY := KEY);
                IF JN.FOUND THEN
                    TA[I] := JN.VALUE;
                ELSE
                    TKNOWN := I;
                END_IF;
                PK := PK + 1;
            ELSE
                PARSING := FALSE;
                IF HF[0] AND HF[1] AND HF[2] AND TKNOWN > 0 THEN
                    SRC_VALID := HV[0] > 0.5;
                    BEAT := TO_INT(HV[1]);
                    Hour := TO_INT(HV[2]);
                    TomOK := HV[3] > 0.5;
                    Known := TKNOWN;
                    FOR J := 0 TO 47 DO
                        IF J < TKNOWN THEN
                            LiveP[J] := TA[J];
                        ELSE
                            LiveP[J] := 0.0;
                        END_IF;
                    END_FOR;
                    DATA_OK := TRUE;
                END_IF;
            END_IF;
        END_IF;
    END_FOR;
END_IF;

IF BEAT <> BEAT_OLD THEN
    BeatAge := 0.0;
    BEAT_OLD := BEAT;
ELSIF BeatAge < 9999.0 THEN
    BeatAge := BeatAge + TS;
END_IF;
OK := Connected AND DATA_OK AND SRC_VALID AND BeatAge < 60.0 AND Known > 0 AND Hour >= 0 AND Hour <= 23;
IF NOT Enable THEN
    DATA_OK := FALSE;
    OK := FALSE;
END_IF;
